# TikTok Auto Poster — Bảo Long vs Bảo An (`@conlaken2025`)

Hệ thống tự động lên kịch bản AI, dựng **Ảnh cuộn (Photo Carousel 3 ảnh `1080×1920`)** và **Video dọc `9:16` (`1080×1920`)** có giọng đọc tiếng Việt + phụ đề khớp tiếng, rồi tự động đăng lên **TikTok** qua **Zernio API** theo lịch cố định 4 bài/ngày bằng **GitHub Actions**.

## Tệp khán giả & Lịch đăng tự động (Giờ Việt Nam `UTC+7`)

- **Tệp người xem:** Nữ 20–45 tuổi đang trong quá trình hôn nhân và nuôi con.
- **06:00** — **Ảnh cuộn (3 ảnh):** Chia sẻ kinh nghiệm buổi sáng (tông ấm áp Kem/Be/Nâu/Hồng đất).
- **09:00** — **Video `9:16`:** Chia sẻ kinh nghiệm sâu sắc (tông ấm áp Hồng đất + video nền Pixabay + giọng nữ `vi-VN-HoaiMyNeural`).
- **12:00** — **Ảnh cuộn (3 ảnh):** Mẹo hay cho mẹ & gia đình (tông ấm áp dễ bấm Lưu).
- **19:00** — **Video `9:16`:** Chủ đề tranh luận / tranh cãi 2 chiều (tông Đỏ/Đen tương phản mạnh kéo Comment).

## Secrets cần cài trên GitHub Repository

Vào **Settings → Secrets and variables → Actions → New repository secret**:

- `ZERNIO_API_KEY`: API Key tạo trên Zernio (`tiktok-autoposter`)
- `ZERNIO_ACCOUNT_ID`: `6b12ceef96f4275e42744e6f` (tùy chọn — đã cấu hình mặc định trong `config.json`)
- `GEMINI_API_KEY`: Google Gemini API Key (dùng để sinh nội dung mới mỗi ngày)
- `PIXABAY_API_KEY`: Pixabay API Key (dùng để lấy video nền chuyển động `9:16` miễn phí bản quyền)

## Chạy thử trên máy cá nhân

```bash
pip install -r requirements.txt
python main.py --slot 06 --dry-run
python main.py --slot 19 --dry-run
```
