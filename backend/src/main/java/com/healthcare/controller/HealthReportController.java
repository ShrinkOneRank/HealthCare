package com.healthcare.controller;

import com.healthcare.entity.HealthReport;
import com.healthcare.service.HealthReportService;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.io.File;
import java.io.IOException;
import java.time.LocalDate;
import java.util.List;

@RestController
@RequestMapping("/api/reports")
public class HealthReportController {
    private final HealthReportService service;

    public HealthReportController(HealthReportService service) {
        this.service = service;
    }

    @GetMapping("/user/{userId}")
    public List<HealthReport> list(@PathVariable Long userId){
        return service.listReports(userId);
    }

    public static class GenerateReq {
        public Long userId;
        public String startDate;
        public String endDate;
    }

    @PostMapping("/generate")
    public ResponseEntity<?> generate(@RequestBody GenerateReq req){
        try {
            if (req.userId == null || req.startDate == null || req.endDate == null) {
                return ResponseEntity.badRequest().body("参数缺失");
            }
            LocalDate s = LocalDate.parse(req.startDate);
            LocalDate e = LocalDate.parse(req.endDate);
            if (e.isBefore(s)) {
                return ResponseEntity.badRequest().body("时间范围无效");
            }
            HealthReport r = service.generate(req.userId, s, e);
            return ResponseEntity.ok(r);
        } catch (IllegalArgumentException ex){
            return ResponseEntity.badRequest().body(ex.getMessage());
        } catch (IllegalStateException ex){
            return ResponseEntity.badRequest().body(ex.getMessage());
        } catch (Exception ex){
            return ResponseEntity.status(500).body("生成失败: " + ex.getMessage());
        }
    }

    @GetMapping("/{id}/file")
    public ResponseEntity<?> file(@PathVariable Long id){
        HealthReport r = service.findById(id);
        if (r == null) return ResponseEntity.notFound().build();
        File f = new File(r.getFilePath());
        if (!f.exists()) return ResponseEntity.notFound().build();
        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_HTML)
            .body(new FileSystemResource(f));
    }

    @GetMapping("/files")
    public ResponseEntity<?> files(){
        try {
            return ResponseEntity.ok(service.listFiles());
        } catch (IOException e) {
            return ResponseEntity.status(500).body("读取失败: " + e.getMessage());
        }
    }

    @GetMapping("/file/by-name/{name}")
    public ResponseEntity<?> fileByName(@PathVariable String name){
        try {
            if (name == null || name.contains("/") || name.contains("..")) return ResponseEntity.badRequest().body("非法文件名");
            File f = new File(service.getStorageDir(), name);
            if (!f.exists()) return ResponseEntity.notFound().build();
            return ResponseEntity.ok()
                    .contentType(MediaType.TEXT_HTML)
                    .body(new FileSystemResource(f));
        } catch (Exception e){
            return ResponseEntity.status(500).body("读取失败: " + e.getMessage());
        }
    }

    @DeleteMapping("/file/by-name/{name}")
    public ResponseEntity<?> deleteByName(@PathVariable String name){
        try {
            boolean ok = service.deleteFile(name);
            if (!ok) return ResponseEntity.notFound().build();
            return ResponseEntity.ok().build();
        } catch (Exception e){
            return ResponseEntity.status(500).body("删除失败: " + e.getMessage());
        }
    }
}