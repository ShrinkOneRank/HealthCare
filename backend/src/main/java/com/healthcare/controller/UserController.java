package com.healthcare.controller;

import com.healthcare.entity.User;
import com.healthcare.entity.Household;
import com.healthcare.repository.UserRepository;
import com.healthcare.repository.HouseholdRepository;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/users")
public class UserController {
    private final UserRepository userRepository;
    private final HouseholdRepository householdRepository;

    public UserController(UserRepository userRepository, HouseholdRepository householdRepository) {
        this.userRepository = userRepository;
        this.householdRepository = householdRepository;
    }

    @PostMapping("/setup-owner")
    public ResponseEntity<?> setupOwner(@RequestBody User update, HttpServletRequest request) {
        Object claims = request.getAttribute("jwtClaims");
        if (claims == null) return ResponseEntity.status(401).body("unauthorized");
        Long userId;
        try {
            userId = Long.valueOf(((io.jsonwebtoken.Claims) claims).getSubject());
        } catch (Exception e) {
            return ResponseEntity.status(401).body("invalid token");
        }
        var optionalUser = userRepository.findById(userId);
        if (optionalUser.isEmpty()) {
            return ResponseEntity.status(404).body("user not found");
        }
        User u = optionalUser.get();
        u.setName(update.getName());
        u.setAge(update.getAge());
        u.setBloodType(update.getBloodType());
        u.setBirthDate(update.getBirthDate());
        u.setHeight(update.getHeight());
        u.setWeight(update.getWeight());
        u.setAllergies(update.getAllergies());
        u.setMajorIllnessHistory(update.getMajorIllnessHistory());
        u.setIsOwner(true);
        if (u.getHousehold() == null) {
            Household h = new Household();
            h.setName("家庭 - " + (update.getName() != null ? update.getName() : "户主"));
            h.setOwnerUserId(u.getId());
            Household savedH = householdRepository.save(h);
            u.setHousehold(savedH);
        }
        userRepository.save(u);
        return ResponseEntity.ok(u);
    }

    @PostMapping("/register")
    public ResponseEntity<User> register(@RequestBody User user) {
        // 支持通过请求体指定 isOwner 为 true（用于户主建档）
        boolean markOwner = Boolean.TRUE.equals(user.getIsOwner());
        User saved = userRepository.save(user);

        // 如果请求中带有 householdId，则把该用户加入到对应家庭（用于成员添加）
        if (user.getHousehold() != null && user.getHousehold().getId() != null) {
            Long hid = user.getHousehold().getId();
            householdRepository.findById(hid).ifPresent(h -> {
                saved.setHousehold(h);
                userRepository.save(saved);
            });
            return ResponseEntity.ok(saved);
        }

        if (markOwner || userRepository.count() == 0) {
            // 为户主创建 household 并关联
            Household h = new Household();
            h.setName("家庭 - " + saved.getName());
            h.setOwnerUserId(saved.getId());
            Household savedH = householdRepository.save(h);
            saved.setHousehold(savedH);
            saved.setIsOwner(true);
            userRepository.save(saved);
        }

        return ResponseEntity.ok(saved);
    }

    @GetMapping
    public ResponseEntity<List<User>> listAll() {
        return ResponseEntity.ok(userRepository.findAll());
    }

    @GetMapping("/household/{hid}")
    public ResponseEntity<List<User>> listByHousehold(@PathVariable Long hid) {
        return ResponseEntity.ok(userRepository.findByHouseholdId(hid));
    }

    @GetMapping("/{id}")
    public ResponseEntity<User> get(@PathVariable Long id) {
        return userRepository.findById(id)
                .map(ResponseEntity::ok)
                .orElse(ResponseEntity.notFound().build());
    }

    @PutMapping("/{id}")
    public ResponseEntity<User> update(@PathVariable Long id, @RequestBody User update) {
        return userRepository.findById(id).map(u -> {
            u.setName(update.getName());
            u.setAge(update.getAge());
            u.setBloodType(update.getBloodType());
            u.setBirthDate(update.getBirthDate());
            u.setHeight(update.getHeight());
            u.setWeight(update.getWeight());
            u.setAllergies(update.getAllergies());
            u.setMajorIllnessHistory(update.getMajorIllnessHistory());
            u.setRelationToOwner(update.getRelationToOwner());
            userRepository.save(u);
            return ResponseEntity.ok(u);
        }).orElse(ResponseEntity.notFound().build());
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<?> delete(@PathVariable Long id) {
        if (!userRepository.existsById(id)) return ResponseEntity.notFound().build();
        userRepository.deleteById(id);
        return ResponseEntity.ok().build();
    }
}
