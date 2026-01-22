package com.healthcare.controller;

import com.healthcare.entity.User;
import com.healthcare.repository.UserRepository;
import com.healthcare.service.QianwenService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/api/report")
public class ReportController {
    private final QianwenService qianwenService;
    private final UserRepository userRepository;

    public ReportController(QianwenService qianwenService, UserRepository userRepository) {
        this.qianwenService = qianwenService;
        this.userRepository = userRepository;
    }

    @PostMapping("/generate/{userId}")
    public ResponseEntity<?> generatePdfReport(@PathVariable Long userId, @RequestBody Map<String, Object> payload) {
        User user = userRepository.findById(userId).orElse(null);
        if (user == null) return ResponseEntity.badRequest().body("User not found");

        // payload 可以包含时间范围和测量数据，当前示例把它序列化后交给千问占位服务
        String analysis = qianwenService.summarizeMeasurements(payload.toString());

        // TODO: 根据分析生成 PDF 并返回文件流或下载链接
        return ResponseEntity.ok(Map.of("analysis", analysis, "pdfUrl", "placeholder://report.pdf"));
    }
}
