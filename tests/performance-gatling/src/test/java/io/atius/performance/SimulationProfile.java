package io.atius.performance;

import static io.gatling.javaapi.core.CoreDsl.*;

import io.gatling.javaapi.core.Assertion;
import io.gatling.javaapi.core.OpenInjectionStep;
import java.time.Duration;
import java.util.List;

/**
 * Shared profile configuration for Gatling simulations controlled via JVM system properties:
 * -Dprofile=smoke|load|stress (default: smoke)
 * -Dp95MaxMs=<int>
 * -DmaxFailPct=<double>
 */
public final class SimulationProfile {

  private SimulationProfile() {}

  public static String profileName() {
    return System.getProperty("profile", "smoke").trim().toLowerCase();
  }

  public static OpenInjectionStep injectionStep() {
    return switch (profileName()) {
      case "load" -> rampUsersPerSec(2).to(15).during(Duration.ofSeconds(45));
      case "stress" -> rampUsersPerSec(5).to(30).during(Duration.ofSeconds(60));
      default -> constantUsersPerSec(0.25).during(Duration.ofSeconds(20)); // ~5 VUs over 20s
    };
  }

  public static int virtualUsers() {
    return switch (profileName()) {
      case "load" -> 15;
      case "stress" -> 30;
      default -> 5;
    };
  }

  public static Duration duration() {
    return switch (profileName()) {
      case "load" -> Duration.ofSeconds(45);
      case "stress" -> Duration.ofSeconds(60);
      default -> Duration.ofSeconds(20);
    };
  }

  public static OpenInjectionStep concurrentStep() {
    return rampUsers(virtualUsers()).during(duration());
  }

  public static List<Assertion> assertions() {
    int defaultP95 = "smoke".equals(profileName()) ? 1500 : 2500;
    int p95MaxMs = Integer.getInteger("p95MaxMs", defaultP95);
    double maxFailPct = Double.parseDouble(System.getProperty("maxFailPct", "2.0"));
    return List.of(
        global().responseTime().percentile(95).lt(p95MaxMs),
        global().failedRequests().percent().lt(maxFailPct)
    );
  }
}
