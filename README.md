# HealthCare 项目（示例）

说明：本仓库包含一个健康管理系统的前后端骨架。

结构：
- backend：Spring Boot 后端（Maven）
- frontend：Vue 3 + Vite 前端

快速开始（需已安装 Java 17、Maven、Node.js）：

后端：

```bash
cd backend
# 配置 src/main/resources/application.properties 中的数据库信息
mvn spring-boot:run
```

前端：

```bash
cd frontend
npm install
npm run dev
```

集成与下一步：
- 后端：实现认证/授权、PDF 报告生成（可用 iText 或 openpdf）、千问模型接入（在 `QianwenService` 中完成真实 HTTP 调用）
- 前端：完善登录/注册流程、成员切换、数据录入表单、历史记录与报表导出交互

请根据需要告诉我想优先实现的部分，我会继续为你补全代码或生成详细实现。