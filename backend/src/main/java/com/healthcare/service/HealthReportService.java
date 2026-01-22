package com.healthcare.service;

import com.healthcare.entity.HealthReport;
import com.healthcare.entity.Measurement;
import com.healthcare.entity.User;
import com.healthcare.repository.HealthReportRepository;
import com.healthcare.repository.MeasurementRepository;
import com.healthcare.repository.UserRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

@Service
public class HealthReportService {
    private final MeasurementRepository measurementRepository;
    private final UserRepository userRepository;
    private final HealthReportRepository healthReportRepository;
    private final ObjectMapper mapper = new ObjectMapper();

    @Value("${health.report.storage:reports}")
    private String storageDir;

    @Value("${health.qwen.api-key:}")
    private String qwenApiKey;

    @Value("${health.qwen.base:https://dashscope.aliyuncs.com/compatible-mode/v1}")
    private String qwenBase;

    public HealthReportService(MeasurementRepository measurementRepository,
                               UserRepository userRepository,
                               HealthReportRepository healthReportRepository) {
        this.measurementRepository = measurementRepository;
        this.userRepository = userRepository;
        this.healthReportRepository = healthReportRepository;
    }

    public List<HealthReport> listReports(Long userId){
        User user = userRepository.findById(userId).orElse(null);
        if (user == null) return List.of();
        return healthReportRepository.findByUserOrderByCreatedAtDesc(user);
    }

    public HealthReport findById(Long id){
        return healthReportRepository.findById(id).orElse(null);
    }

    public List<FileInfo> listFiles() throws IOException {
        Path root = Path.of(storageDir);
        if (!Files.exists(root)) return List.of();
        try (var stream = Files.list(root)) {
            return stream
                    .filter(Files::isRegularFile)
                    .filter(p -> {
                        String fn = p.getFileName().toString().toLowerCase();
                        return fn.endsWith(".html") || fn.endsWith(".txt") || fn.endsWith(".pdf");
                    })
                    .map(p -> toFileInfo(root, p))
                    .sorted((a,b)-> Long.compare(b.modified, a.modified))
                    .toList();
        }
    }

    private FileInfo toFileInfo(Path root, Path p){
        try {
            BasicFileAttributes attrs = Files.readAttributes(p, BasicFileAttributes.class);
            FileInfo info = new FileInfo();
            info.name = p.getFileName().toString();
            info.size = attrs.size();
            info.modified = attrs.lastModifiedTime().toMillis();
            info.path = root.relativize(p).toString().replace("\\", "/");
            return info;
        } catch (IOException e) {
            FileInfo info = new FileInfo();
            info.name = p.getFileName().toString();
            info.size = 0;
            info.modified = 0;
            info.path = p.getFileName().toString();
            return info;
        }
    }

    public boolean deleteFile(String name) throws IOException {
        if (name == null || name.contains("/") || name.contains("..")) return false;
        Path root = Path.of(storageDir);
        Path target = root.resolve(name).normalize();
        if (!target.startsWith(root) || !Files.exists(target)) return false;
        Files.delete(target);
        healthReportRepository.findAll().stream()
                .filter(r -> name.equals(r.getFileName()))
                .forEach(r -> healthReportRepository.deleteById(r.getId()));
        return true;
    }

    public HealthReport generate(Long userId, LocalDate startDate, LocalDate endDate) throws Exception {
        if (startDate == null || endDate == null || endDate.isBefore(startDate)) {
            throw new IllegalArgumentException("时间范围无效");
        }
        User user = userRepository.findById(userId).orElseThrow(() -> new IllegalArgumentException("用户不存在"));
        LocalDateTime start = startDate.atStartOfDay();
        LocalDateTime end = endDate.atTime(23,59,59);
        List<Measurement> list = measurementRepository.findByUserAndMeasuredAtBetweenOrderByMeasuredAtDesc(user, start, end);
        if (list.isEmpty()) {
            throw new IllegalStateException("所选时间段无健康记录");
        }

        String plain = buildPlainText(list, user);
        String reportHtml = callQwenForHtml(plain, user.getName());
        Path htmlPath = saveReportHtml(reportHtml, user.getName(), LocalDate.now());

        HealthReport report = new HealthReport();
        report.setUser(user);
        report.setStartDate(startDate);
        report.setEndDate(endDate);
        report.setCreatedAt(LocalDateTime.now());
        report.setFilePath(htmlPath.toAbsolutePath().toString());
        report.setFileName(htmlPath.getFileName().toString());
        healthReportRepository.save(report);
        return report;
    }

    private String buildPlainText(List<Measurement> list, User user){
        StringBuilder sb = new StringBuilder();
        sb.append("用户: ").append(user.getName()).append("\n");
        sb.append("手机号: ").append(user.getPhone()).append("\n");
        sb.append("记录条数: ").append(list.size()).append("\n\n");
        for (Measurement m : list){
            sb.append("时间: ").append(m.getMeasuredAt()).append("\n");
            if (m.getWeight()!=null) sb.append("体重: ").append(m.getWeight()).append(" kg\n");
            if (m.getSystolic()!=null || m.getDiastolic()!=null) sb.append("血压: ").append(m.getSystolic()).append("/").append(m.getDiastolic()).append(" mmHg\n");
            if (m.getGlucose()!=null) sb.append("血糖: ").append(m.getGlucose()).append(" mmol/L\n");
            if (m.getSleepHours()!=null) sb.append("睡眠: ").append(m.getSleepHours()).append(" 小时\n");
            if (m.getNote()!=null) sb.append("备注: ").append(m.getNote()).append("\n");
            sb.append("-----\n");
        }
        sb.append("请基于上述数据生成健康报告，总结趋势、异常与建议。仅返回完整可编译的 LaTeX，不要代码块标记。");
        return sb.toString();
    }

    private String callQwenForHtml(String text, String title) throws Exception {
        if (qwenApiKey == null || qwenApiKey.isBlank()) {
            throw new IllegalStateException("Qwen API Key 未配置");
        }
        HttpClient client = HttpClient.newHttpClient();
        ObjectNode root = mapper.createObjectNode();
        ArrayNode messages = mapper.createArrayNode();
        ObjectNode sys = mapper.createObjectNode();
        sys.put("role","system");
        sys.put("content","你是健康数据分析专家，请输出一份可直接展示的 HTML 健康报告：\n1) 返回完整 HTML 字符串，包含 <html><body> 结构；可使用内联样式提升可读性。\n2) 禁止脚本、iframe、外部资源引用（不要 <script> / <iframe> / 远程链接）。\n3) 使用清晰的小节标题、段落、无序/有序列表，但不要使用代码块、Markdown 或 LaTeX。\n4) 直接输出 HTML 内容，不要解释或添加额外文字。");
        messages.add(sys);
        ObjectNode user = mapper.createObjectNode();
        user.put("role","user");
        user.put("content", text);
        messages.add(user);
        root.put("model","qwen-plus");
        root.set("messages", messages);

        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(qwenBase + "/chat/completions"))
                .header("Authorization", "Bearer " + qwenApiKey)
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(root.toString(), StandardCharsets.UTF_8))
                .build();
        HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() >= 300) {
            throw new IllegalStateException("Qwen 调用失败: " + resp.body());
        }
        String content = mapper.readTree(resp.body()).path("choices").path(0).path("message").path("content").asText();
        if (content == null || content.isBlank()) {
            throw new IllegalStateException("Qwen 未返回内容");
        }
        return normalizeHtml(content);
    }

    private String normalizeHtml(String content){
        String c = content.trim();
        // strip fences if any
        c = c.replaceAll("```[a-zA-Z]*", "").replace("```", "");
        // basic guard: remove script/iframe tags if any slipped in
        c = c.replaceAll("(?is)<script.*?</script>", "");
        c = c.replaceAll("(?is)<iframe.*?</iframe>", "");
        boolean hasHtml = c.toLowerCase().contains("<html");
        if (!hasHtml) {
            c = "<html><body>" + c + "</body></html>";
        }
        String lower = c.toLowerCase();
        if (!lower.contains("<meta charset")) {
            if (lower.contains("<head")) {
                c = c.replaceFirst("(?is)<head>", "<head><meta charset=\"UTF-8\">\n");
            } else {
                c = c.replaceFirst("(?is)<html>", "<html><head><meta charset=\"UTF-8\"></head>");
            }
        }
        return c;
    }

    public String getStorageDir(){
        return storageDir;
    }

    private Path saveReportHtml(String content, String userName, LocalDate date) throws IOException {
        Path root = Path.of(storageDir);
        Files.createDirectories(root);
        String safeUser = (userName == null || userName.isBlank()) ? "user" : userName;
        // 允许中英文、数字、下划线和连字符，其余替换为下划线以避免非法文件名
        safeUser = safeUser.replaceAll("[^\\p{IsLetter}\\p{IsDigit}_-]+", "_");
        if (safeUser.isBlank()) safeUser = "user";
        String datePart = (date != null) ? date.toString() : LocalDate.now().toString();
        String base = safeUser + "-" + datePart;
        Path html = root.resolve(base + ".html");
        // 如果同名已存在，追加短 UUID 确保唯一
        if (Files.exists(html)) {
            String suffix = UUID.randomUUID().toString().substring(0, 8);
            html = root.resolve(base + "-" + suffix + ".html");
        }
        Files.writeString(html, content, StandardCharsets.UTF_8);
        return html;
    }

    public static class FileInfo {
        public String name;
        public long size;
        public long modified;
        public String path;
    }
}