package com.healthcare.repository;

import com.healthcare.entity.Measurement;
import com.healthcare.entity.User;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.LocalDateTime;
import java.util.List;

public interface MeasurementRepository extends JpaRepository<Measurement, Long> {
    List<Measurement> findByUserOrderByMeasuredAtDesc(User user);
    List<Measurement> findByUserAndMeasuredAtBetweenOrderByMeasuredAtDesc(User user, LocalDateTime start, LocalDateTime end);
}
