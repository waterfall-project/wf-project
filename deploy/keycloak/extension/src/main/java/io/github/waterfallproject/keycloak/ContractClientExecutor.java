// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
package io.github.waterfallproject.keycloak;

import org.keycloak.OAuth2Constants;
import org.keycloak.OAuthErrorException;
import org.keycloak.jose.jws.JWSInputException;
import org.keycloak.models.ClientModel;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.protocol.oidc.OIDCConfigAttributes;
import org.keycloak.protocol.oidc.endpoints.request.AuthorizationEndpointRequest;
import org.keycloak.protocol.oidc.grants.device.clientpolicy.context.DeviceAuthorizationRequestContext;
import org.keycloak.protocol.oidc.utils.OAuth2Code;
import org.keycloak.protocol.oidc.utils.OIDCResponseType;
import org.keycloak.representations.idm.ClientPolicyExecutorConfigurationRepresentation;
import org.keycloak.services.clientpolicy.ClientPolicyContext;
import org.keycloak.services.clientpolicy.ClientPolicyException;
import org.keycloak.services.clientpolicy.context.AuthorizationRequestContext;
import org.keycloak.services.clientpolicy.context.TokenRefreshContext;
import org.keycloak.services.clientpolicy.context.TokenRequestContext;
import org.keycloak.services.clientpolicy.executor.ClientPolicyExecutorProvider;
import org.keycloak.util.TokenUtil;

/**
 * Holds a client of the contract, one that has the scope {@code waterfall-api}, to what Waterfall
 * asks of it, whatever the administrator who declared it wrote (US-5270).
 *
 * <p>Keycloak judges its own rule of the consent when a client is made or changed, when its scopes
 * are not looked at, and has none for the lifespan of a token. This one judges the client at each
 * request that leads to a token:
 *
 * <ul>
 *   <li>in the name of a person, the client asks for her consent: the setting is written on the
 *       client before Keycloak reads it, in the same request, so that it holds for a client given
 *       the scope after it was made, or whose setting was changed since;
 *   <li>a grant that gives a token in the name of a person without showing her the page of the
 *       consent is refused;
 *   <li>no access token comes by the browser: a request for authorization by the implicit flow is
 *       refused, whatever its token would live, and so is one by a hybrid flow whose answer carries
 *       an access token; {@code code id_token}, whose answer carries none, is not;
 *   <li>no request for authorization without a proof of possession (PKCE) by {@code S256}, whatever
 *       the client is set to; the setting is not written on the client;
 *   <li>no token for a code bound to no such proof: Keycloak gives one without a request for
 *       authorization to who signs in by the link of a forgotten password, and the code is worth
 *       nothing;
 *   <li>an access token never lives longer than the realm says, a service account's included;
 *   <li>no offline token, where the policy of the realm that refuses them does not see the scopes:
 *       the device grant, and the refresh of one lent before the client had the scope.
 * </ul>
 */
public final class ContractClientExecutor
    implements ClientPolicyExecutorProvider<ClientPolicyExecutorConfigurationRepresentation> {

  /** The scope that declares a client for the API (realm/waterfall.yaml). */
  static final String SCOPE = "waterfall-api";

  private final KeycloakSession session;

  ContractClientExecutor(KeycloakSession session) {
    this.session = session;
  }

  @Override
  public String getProviderId() {
    return ContractClientExecutorFactory.ID;
  }

  @Override
  public void executeOnEvent(ClientPolicyContext context) throws ClientPolicyException {
    ClientModel client = session.getContext().getClient();
    if (client == null || !isOfContract(client)) {
      return;
    }
    switch (context.getEvent()) {
      case AUTHORIZATION_REQUEST,
          TOKEN_REQUEST,
          TOKEN_REFRESH,
          TOKEN_EXCHANGE_REQUEST,
          DEVICE_AUTHORIZATION_REQUEST,
          DEVICE_TOKEN_REQUEST -> {
        refuseUnsafeAuthorization(context);
        refuseUnprovedCode(context);
        refuseLongerToken(client, context);
        refuseOfflineToken(client, context);
        if (!client.isConsentRequired()) {
          client.setConsentRequired(true);
        }
      }
      case SERVICE_ACCOUNT_TOKEN_REQUEST -> refuseLongerToken(client, context);
      case RESOURCE_OWNER_PASSWORD_CREDENTIALS_REQUEST,
          BACKCHANNEL_AUTHENTICATION_REQUEST,
          BACKCHANNEL_TOKEN_REQUEST,
          JWT_AUTHORIZATION_GRANT ->
          throw refused(
              OAuthErrorException.UNAUTHORIZED_CLIENT,
              "A client of the scope " + SCOPE + " needs a grant that asks for the consent");
      default -> {
        // Nothing else lends a token.
      }
    }
  }

  /** Tells whether a client has the scope of the API, one it asks for by its name included. */
  private static boolean isOfContract(ClientModel client) {
    return client.getClientScopes(true).containsKey(SCOPE)
        || client.getClientScopes(false).containsKey(SCOPE);
  }

  /**
   * Refuses a request for authorization that would give an access token by the browser, or a code
   * without a proof of possession.
   *
   * <p>Both are read in the request as Keycloak holds it, and binds the code to it: the parameters
   * of the address, those of a request object or of a pushed request laid over them. Those of the
   * address alone ({@code getRequestParameters()}) would not say what Keycloak does.
   */
  private static void refuseUnsafeAuthorization(ClientPolicyContext context)
      throws ClientPolicyException {
    if (!(context instanceof AuthorizationRequestContext authorization)) {
      return;
    }
    OIDCResponseType responseType = authorization.getParsedResponseType();
    if (responseType.isImplicitFlow()) {
      throw refused(
          OAuthErrorException.UNAUTHORIZED_CLIENT,
          "A client of the scope " + SCOPE + " does not use the implicit flow");
    }
    if (responseType.hasResponseType(OIDCResponseType.TOKEN)) {
      throw refused(
          OAuthErrorException.UNAUTHORIZED_CLIENT,
          "A client of the scope " + SCOPE + " receives no access token by the browser");
    }
    AuthorizationEndpointRequest request = authorization.getAuthorizationEndpointRequest();
    if (!isProved(request.getCodeChallenge(), request.getCodeChallengeMethod())) {
      throw refused(
          OAuthErrorException.INVALID_REQUEST,
          "A client of the scope " + SCOPE + " needs a proof of possession (PKCE) by S256");
    }
  }

  /**
   * Refuses the exchange of a code that is bound to no proof of possession by {@code S256}.
   *
   * <p>A code may come without a request for authorization, which {@link
   * #refuseUnsafeAuthorization} judges: the page of the forgotten password, opened with the client
   * and its return address, signs the person in for that client. Every code is exchanged by one
   * grant, which raises this event after Keycloak has read the code, used it up, and compared the
   * verifier with the challenge it is bound to, if any: a code bound by {@code S256} that comes
   * here is proved.
   */
  private static void refuseUnprovedCode(ClientPolicyContext context) throws ClientPolicyException {
    if (!(context instanceof TokenRequestContext exchange)) {
      return;
    }
    OAuth2Code code = exchange.getParseResult().getCodeData();
    if (!isProved(code.getCodeChallenge(), code.getCodeChallengeMethod())) {
      throw refused(
          OAuthErrorException.INVALID_GRANT,
          "A code of a client of the scope "
              + SCOPE
              + " needs a proof of possession (PKCE) by S256");
    }
  }

  /**
   * Tells whether a request for authorization, or a code, carries a proof of possession that hides
   * its secret.
   *
   * @param challenge the {@code code_challenge}, whose form Keycloak has judged; {@code null} for
   *     none
   * @param method the {@code code_challenge_method}; {@code null} for none, which is {@code plain}
   *     (RFC 7636, section 4.3)
   */
  static boolean isProved(String challenge, String method) {
    return challenge != null && OAuth2Constants.PKCE_METHOD_S256.equals(method);
  }

  private void refuseLongerToken(ClientModel client, ClientPolicyContext context)
      throws ClientPolicyException {
    RealmModel realm = session.getContext().getRealm();
    if (isLonger(
        client.getAttribute(OIDCConfigAttributes.ACCESS_TOKEN_LIFESPAN),
        realm.getAccessTokenLifespan())) {
      throw refused(
          OAuthErrorException.INVALID_REQUEST,
          "The access token of a client of the scope " + SCOPE + " outlives that of the realm");
    }
  }

  /**
   * Tells whether the lifespan a client sets for its access tokens may exceed that of the realm.
   *
   * @param ofClient the setting of the client, in seconds; {@code null} or blank for one that
   *     follows the realm; a negative one, which Keycloak reads as the life of the session, and one
   *     that is no number are held longer
   * @param ofRealm the lifespan of the realm, in seconds
   */
  static boolean isLonger(String ofClient, int ofRealm) {
    if (ofClient == null || ofClient.isBlank()) {
      return false;
    }
    try {
      int seconds = Integer.parseInt(ofClient);
      return seconds < 0 || seconds > ofRealm;
    } catch (NumberFormatException unreadable) {
      return true;
    }
  }

  private static void refuseOfflineToken(ClientModel client, ClientPolicyContext context)
      throws ClientPolicyException {
    boolean offline =
        switch (context) {
          case DeviceAuthorizationRequestContext device ->
              TokenUtil.isOfflineTokenRequested(device.getRequest().getScope())
                  || client.getClientScopes(true).containsKey(OAuth2Constants.OFFLINE_ACCESS);
          case TokenRefreshContext refresh ->
              isOffline(refresh.getParams().getFirst(OAuth2Constants.REFRESH_TOKEN));
          default -> false;
        };
    if (offline) {
      throw refused(
          OAuthErrorException.INVALID_REQUEST,
          "A client of the scope " + SCOPE + " has no offline token");
    }
  }

  /** Tells whether a refresh token is an offline one; Keycloak refuses one that cannot be read. */
  static boolean isOffline(String refreshToken) {
    try {
      return TokenUtil.TOKEN_TYPE_OFFLINE.equals(TokenUtil.getRefreshToken(refreshToken).getType());
    } catch (JWSInputException unreadable) {
      return false;
    }
  }

  private static ClientPolicyException refused(String error, String reason) {
    return new ClientPolicyException(error, reason);
  }
}
