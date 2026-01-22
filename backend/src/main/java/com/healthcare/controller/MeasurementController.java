package com.healthcare.controller;

import com.healthcare.entity.Measurement;
import com.healthcare.entity.User;
import com.healthcare.repository.MeasurementRepository;
import com.healthcare.repository.UserRepository;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDateTime;
import java.util.List;

@RestController
@RequestMapping("/api/measurements")
public class MeasurementController {
    private final MeasurementRepository measurementRepository;
    private final UserRepository userRepository;

    public MeasurementController(MeasurementRepository measurementRepository, UserRepository userRepository) {
        this.measurementRepository = measurementRepository;
        this.userRepository = userRepository;
    }

    @PostMapping("/add/{userId}")
    public ResponseEntity<?> addMeasurement(@PathVariable Long userId, @RequestBody Measurement measurement) {
        User user = userRepository.findById(userId).orElse(null);
        if (user == null) return ResponseEntity.badRequest().body("User not found");
        measurement.setUser(user);
        measurement.setMeasuredAt(LocalDateTime.now());
        measurementRepository.save(measurement);
        return ResponseEntity.ok(measurement);
    }

    @GetMapping("/user/{userId}")
    public ResponseEntity<List<Measurement>> listByUser(@PathVariable Long userId) {
        User user = userRepository.findById(userId).orElse(null);
        if (user == null) return ResponseEntity.notFound().build();
        List<Measurement> list = measurementRepository.findByUserOrderByMeasuredAtDesc(user);
        return ResponseEntity.ok(list);
    }

    @GetMapping("/{id}")
    public ResponseEntity<Measurement> getById(@PathVariable Long id) {
        return measurementRepository.findById(id).map(ResponseEntity::ok).orElse(ResponseEntity.notFound().build());
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<?> delete(@PathVariable Long id) {
        if (!measurementRepository.existsById(id)) return ResponseEntity.notFound().build();
        measurementRepository.deleteById(id);
        return ResponseEntity.ok().build();
    }

    @PutMapping("/{id}")
    public ResponseEntity<Measurement> update(@PathVariable Long id, @RequestBody Measurement update) {
        return measurementRepository.findById(id).map(m -> {
            m.setWeight(update.getWeight());
            m.setSystolic(update.getSystolic());
            m.setDiastolic(update.getDiastolic());
            m.setGlucose(update.getGlucose());
            m.setSleepHours(update.getSleepHours());
            m.setNote(update.getNote());
            measurementRepository.save(m);
            return ResponseEntity.ok(m);
        }).orElse(ResponseEntity.notFound().build());
    }

    @GetMapping("/user/{userId}/range")
    public ResponseEntity<List<Measurement>> listByUserRange(@PathVariable Long userId, @RequestParam String start, @RequestParam String end) {
        User user = userRepository.findById(userId).orElse(null);
        if (user == null) return ResponseEntity.notFound().build();
        LocalDateTime s = LocalDateTime.parse(start);
        LocalDateTime e = LocalDateTime.parse(end);
        List<Measurement> list = measurementRepository.findByUserAndMeasuredAtBetweenOrderByMeasuredAtDesc(user, s, e);
        return ResponseEntity.ok(list);
    }
}
