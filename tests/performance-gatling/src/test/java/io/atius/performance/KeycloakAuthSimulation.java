package io.atius.performance;

import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

import io.gatling.javaapi.core.ScenarioBuilder;
import io.gatling.javaapi.core.Simulation;
import io.gatling.javaapi.http.HttpProtocolBuilder;

/**
 * Benchmarks OIDC discovery and login surfaces across auth.atius.io and sso.atius.io.
 */
public class KeycloakAuthSimulation extends Simulation {

  private final HttpProtocolBuilder httpProtocol = http
      .baseUrl("https://auth.atius.io")
      .acceptHeader("application/json,text/html,application/xhtml+xml;q=0.9,*/*;q=0.8")
      .userAgentHeader("Atius-Gatling-Performance/1.0");

  private final ScenarioBuilder scn = scenario("Keycloak Auth & SSO (" + SimulationProfile.profileName() + ")")
      .exec(
          http("OIDC Discovery (auth.atius.io)")
              .get("/realms/atius/.well-known/openid-configuration")
              .check(status().is(200))
              .check(jsonPath("$.issuer").is("https://auth.atius.io/realms/atius"))
      )
      .pause(1)
      .exec(
          http("Keycloak OIDC Auth Endpoint (auth.atius.io)")
              .get("/realms/atius/protocol/openid-connect/auth")
              .queryParam("client_id", "account-console")
              .queryParam("response_type", "code")
              .queryParam("scope", "openid")
              .queryParam("redirect_uri", "https://auth.atius.io/realms/atius/account/")
              .queryParam("code_challenge", "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")
              .queryParam("code_challenge_method", "S256")
              .check(status().in(200, 302))
      )
      .pause(1)
      .exec(
          http("Atius SSO Login (sso.atius.io)")
              .get("https://sso.atius.io/login")
              .check(status().is(200))
      );

  {
    setUp(scn.injectOpen(SimulationProfile.concurrentStep()))
        .protocols(httpProtocol)
        .assertions(SimulationProfile.assertions());
  }
}
