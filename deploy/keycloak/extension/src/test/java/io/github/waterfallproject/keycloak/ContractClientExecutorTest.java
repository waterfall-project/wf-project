// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
package io.github.waterfallproject.keycloak;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

class ContractClientExecutorTest {

  private static final int REALM = 300;

  @ParameterizedTest
  @NullSource
  @ValueSource(strings = {"", " ", "0", "60", "300"})
  void aLifespanWithinThatOfTheRealmIsNotLonger(String ofClient) {
    assertFalse(ContractClientExecutor.isLonger(ofClient, REALM));
  }

  @ParameterizedTest
  @ValueSource(strings = {"301", "36000", "-1", "ten hours", "99999999999"})
  void aLongerLifespanOneOfTheSessionAndOneThatIsNoNumberAreLonger(String ofClient) {
    assertTrue(ContractClientExecutor.isLonger(ofClient, REALM));
  }

  @Test
  void onlyAChallengeByS256IsAProof() {
    String challenge = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";
    assertTrue(ContractClientExecutor.isProved(challenge, "S256"));
    assertFalse(ContractClientExecutor.isProved(challenge, "plain"));
    assertFalse(ContractClientExecutor.isProved(challenge, null));
    assertFalse(ContractClientExecutor.isProved(null, "S256"));
    assertFalse(ContractClientExecutor.isProved(null, null));
  }

  @Test
  void aRefreshTokenThatCannotBeReadIsLeftToKeycloak() {
    assertFalse(ContractClientExecutor.isOffline("not-a-token"));
  }
}
