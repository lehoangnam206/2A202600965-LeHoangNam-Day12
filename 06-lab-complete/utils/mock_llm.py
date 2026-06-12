"""Mock LLM used for the lab so the app can run without a real API key."""
import random
import time


MOCK_RESPONSES = {
    "default": [
        "Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.",
        "Agent đang hoạt động tốt! Câu hỏi của bạn đã được nhận.",
        "Tôi là AI agent được deploy lên cloud. Đây là phản hồi mock cho lab deployment.",
    ],
    "docker": [
        "Docker đóng gói app và dependencies thành image để chạy nhất quán ở local, CI và cloud."
    ],
    "deploy": [
        "Deployment là quá trình đưa service từ máy local lên môi trường có public URL, logs, health checks và config riêng."
    ],
    "redis": [
        "Redis được dùng để lưu state dùng chung như session, rate limit và budget khi app scale nhiều instance."
    ],
}


def ask(question: str, delay: float = 0.1) -> str:
    time.sleep(delay + random.uniform(0, 0.05))
    question_lower = question.lower()
    for keyword, responses in MOCK_RESPONSES.items():
        if keyword in question_lower:
            return random.choice(responses)
    return random.choice(MOCK_RESPONSES["default"])
