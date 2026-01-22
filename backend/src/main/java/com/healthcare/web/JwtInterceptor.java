package com.healthcare.web;

import com.healthcare.util.JwtUtil;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jws;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@Component
public class JwtInterceptor implements HandlerInterceptor {
    private final JwtUtil jwtUtil;

    public JwtInterceptor(JwtUtil jwtUtil) {
        this.jwtUtil = jwtUtil;
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) throws Exception {
        String path = request.getRequestURI();
        if ("OPTIONS".equalsIgnoreCase(request.getMethod())) return true;
        if (path.startsWith("/api/auth/login") || path.startsWith("/api/auth/register") || path.startsWith("/h2")) return true;
        String auth = request.getHeader("Authorization");
        if (auth == null || !auth.startsWith("Bearer ")) {
            response.setHeader("X-JWT-Error", "MissingToken");
            response.setStatus(HttpStatus.UNAUTHORIZED.value());
            return false;
        }
        String token = auth.substring(7);
        try {
            Jws<Claims> claims = jwtUtil.validate(token);
            request.setAttribute("jwtClaims", claims.getBody());
            return true;
        } catch (Exception ex) {
            response.setStatus(HttpStatus.UNAUTHORIZED.value());
            response.setHeader("X-JWT-Error", ex.getClass().getSimpleName());
            return false;
        }
    }
}
