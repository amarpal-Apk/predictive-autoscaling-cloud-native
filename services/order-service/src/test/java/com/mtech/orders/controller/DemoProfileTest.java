package com.mtech.orders.controller;

import com.mtech.orders.repository.OrderRepository;
import com.mtech.orders.service.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.micrometer.metrics.test.autoconfigure.AutoConfigureMetrics;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.resttestclient.TestRestTemplate;
import org.springframework.boot.resttestclient.autoconfigure.AutoConfigureTestRestTemplate;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;

import javax.sql.DataSource;

import static org.assertj.core.api.Assertions.assertThat;

@ActiveProfiles("demo")
@AutoConfigureMetrics
@AutoConfigureTestRestTemplate
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class DemoProfileTest {

    @Autowired
    private ApplicationContext context;

    @Autowired
    private TestRestTemplate http;

    @Test
    void startsWithoutDatabaseBeansAndServesLightweightEndpoints() {
        assertThat(context.getBeansOfType(DataSource.class)).isEmpty();
        assertThat(context.getBeansOfType(OrderRepository.class)).isEmpty();
        assertThat(context.getBeansOfType(OrderService.class)).isEmpty();

        var hello = http.getForEntity("/api/hello", String.class);
        assertThat(hello.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(hello.getHeaders().getContentType().isCompatibleWith(MediaType.TEXT_PLAIN)).isTrue();
        assertThat(hello.getBody()).isEqualTo("Hello World!");
        assertThat(http.getForObject("/api/test", String.class)).isEqualTo("Order service is running");
        assertThat(http.getForEntity("/api/orders", String.class).getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        assertThat(http.getForEntity("/actuator/health/readiness", String.class).getStatusCode())
                .isEqualTo(HttpStatus.OK);

        var scrape = http.getForEntity("/actuator/prometheus", String.class);
        assertThat(scrape.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(scrape.getBody()).containsPattern("(?m)^http_server_requests_seconds_count\\{[^}]*uri=\"/api/hello\"")
                .containsPattern("(?m)^http_server_requests_seconds_bucket\\{[^}]*uri=\"/api/hello\"")
                .contains("jvm_memory_used_bytes", "process_cpu_usage");
    }
}
