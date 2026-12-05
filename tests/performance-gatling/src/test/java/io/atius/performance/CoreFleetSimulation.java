package io.atius.performance;

import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

import io.gatling.javaapi.core.ScenarioBuilder;
import io.gatling.javaapi.core.Simulation;
import io.gatling.javaapi.http.HttpProtocolBuilder;

/**
 * Benchmarks lightweight public entrypoints across core Atius fleet portals.
 */
public class CoreFleetSimulation extends Simulation {

  private final HttpProtocolBuilder httpProtocol = http
      .acceptHeader("text/html,application/json,application/xhtml+xml;q=0.9,*/*;q=0.8")
      .userAgentHeader("Atius-Gatling-Performance/1.0");

  private final ScenarioBuilder scn = scenario("Core Fleet Entrypoints (" + SimulationProfile.profileName() + ")")
      .exec(
          http("ONLYOFFICE Apps (docs.atius.io)")
              .get("https://docs.atius.io/")
              .check(status().in(200, 302))
      )
      .pause(1)
      .exec(
          http("GitLab Sign-In (gitlab.atius.io)")
              .get("https://gitlab.atius.io/users/sign_in")
              .check(status().in(200, 302))
      )
      .pause(1)
      .exec(
          http("Atius Admin Portal (admin.atius.io)")
              .get("https://admin.atius.io/")
              .check(status().in(200, 302))
      )
      .pause(1)
      .exec(
          http("Atius Router Status (router.atius.com.br)")
              .get("https://router.atius.com.br/api/status")
              .check(status().is(200))
              .check(jsonPath("$.success").is("true"))
      )
      .pause(1)
      .exec(
          http("Atius Trade Portal (trade.atius.io)")
              .get("https://trade.atius.io/")
              .check(status().in(200, 302, 307))
      );

  {
    setUp(scn.injectOpen(SimulationProfile.concurrentStep()))
        .protocols(httpProtocol)
        .assertions(SimulationProfile.assertions());
  }
}
