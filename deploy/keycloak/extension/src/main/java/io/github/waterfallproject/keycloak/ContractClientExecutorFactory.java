// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
package io.github.waterfallproject.keycloak;

import java.util.List;
import org.keycloak.Config;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.KeycloakSessionFactory;
import org.keycloak.provider.ProviderConfigProperty;
import org.keycloak.services.clientpolicy.executor.ClientPolicyExecutorProviderFactory;

/** Declares the rule {@code waterfall-contract-client}, named by a client profile of the realm. */
public final class ContractClientExecutorFactory implements ClientPolicyExecutorProviderFactory {

  /** The name of the rule in a client profile. */
  public static final String ID = "waterfall-contract-client";

  @Override
  public ContractClientExecutor create(KeycloakSession session) {
    return new ContractClientExecutor(session);
  }

  @Override
  public void init(Config.Scope config) {
    // Nothing to configure.
  }

  @Override
  public void postInit(KeycloakSessionFactory factory) {
    // Nothing to prepare.
  }

  @Override
  public void close() {
    // Nothing held.
  }

  @Override
  public String getId() {
    return ID;
  }

  @Override
  public String getHelpText() {
    return "Holds a client of the scope waterfall-api to the consent of the person, to a proof of"
        + " possession, and to the token lifespan of the realm.";
  }

  /** The rule takes no value. */
  @Override
  public List<ProviderConfigProperty> getConfigProperties() {
    return List.of();
  }
}
