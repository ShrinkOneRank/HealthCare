package com.healthcare.controller;

import com.healthcare.entity.Household;
import com.healthcare.repository.HouseholdRepository;
import com.healthcare.repository.UserRepository;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.stream.Collectors;

@RestController
@RequestMapping("/api/households")
public class HouseholdController {
    private final HouseholdRepository householdRepository;
    private final UserRepository userRepository;

    public HouseholdController(HouseholdRepository householdRepository, UserRepository userRepository) {
        this.householdRepository = householdRepository;
        this.userRepository = userRepository;
    }

    @GetMapping("/by-owner")
    public ResponseEntity<List<Household>> findByOwnerName(@RequestParam("name") String name) {
        if (name == null || name.isBlank()) return ResponseEntity.badRequest().build();
        var owners = userRepository.findByNameContainingIgnoreCase(name).stream()
                .filter(u -> Boolean.TRUE.equals(u.getIsOwner()))
                .filter(u -> u.getHousehold() != null)
                .collect(Collectors.toList());
        var householdIds = owners.stream().map(u -> u.getHousehold().getId()).distinct().toList();
        var households = householdRepository.findAllById(householdIds);
        return ResponseEntity.ok(households);
    }
}
