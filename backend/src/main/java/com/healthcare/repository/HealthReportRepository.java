package com.healthcare.repository;

import com.healthcare.entity.HealthReport;
import com.healthcare.entity.User;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface HealthReportRepository extends JpaRepository<HealthReport, Long> {
    List<HealthReport> findByUserOrderByCreatedAtDesc(User user);
}