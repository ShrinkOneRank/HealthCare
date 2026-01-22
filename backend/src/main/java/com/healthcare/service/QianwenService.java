package com.healthcare.service;

import org.springframework.stereotype.Service;

@Service
public class QianwenService {
    // 占位：此处用于调用千问大模型进行报告生成或文本分析
    // 实际实现应注入 HTTP 客户端/SDK 并使用 API Key

    public String summarizeMeasurements(String measurementsJson) {
        // TODO: 调用千问模型，当前返回占位文本
        return "[Qianwen 分析占位] 总体健康趋势良好，建议保持目前生活习惯。";
    }
}
