package com.healthcare.config;

import com.healthcare.service.HealthReportService;
import com.healthcare.web.JwtInterceptor;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

import java.nio.file.Path;

@Configuration
public class WebConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/**")
                .allowedOrigins("http://localhost:5173")
                .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
                .allowedHeaders("*")
                .exposedHeaders("X-JWT-Error")
                .allowCredentials(true)
                .maxAge(3600);
    }

    private final JwtInterceptor jwtInterceptor;
    private final HealthReportService healthReportService;

    public WebConfig(JwtInterceptor jwtInterceptor, HealthReportService healthReportService) {
        this.jwtInterceptor = jwtInterceptor;
        this.healthReportService = healthReportService;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(jwtInterceptor)
                .addPathPatterns("/api/**")
                .excludePathPatterns("/api/auth/login", "/api/auth/register");
    }

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        Path root = Path.of(healthReportService.getStorageDir()).toAbsolutePath();
        String location = "file:" + root.toString() + "/";
        registry.addResourceHandler("/reports/**").addResourceLocations(location);
    }
}
