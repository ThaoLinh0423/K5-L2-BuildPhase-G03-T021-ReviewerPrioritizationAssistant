package com.reviewer.config;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.servlet.config.annotation.*;
@Configuration
public class WebConfig implements WebMvcConfigurer {
 @Value("${app.frontend-origin}") String origin;
 public void addCorsMappings(CorsRegistry r){r.addMapping("/**").allowedOrigins(origin).allowedMethods("GET","POST","PATCH","OPTIONS").allowedHeaders("*");}
}
