# iDroid-On-Action

Chạy thử [iDroid](https://github.com/tiann/iDroid#running-in-docker) trên runner Linux ARM64 của GitHub Actions. Cloudflare Quick Tunnel cung cấp URL HTTPS tạm thời cho giao diện web tại `127.0.0.1:8080`.

## Mở một phiên

1. Vào [Actions → iDroid](https://github.com/assnssters/iDroid-On-Action/actions/workflows/idroid.yml), chọn **Run workflow**, chọn thời lượng rồi bấm **Run workflow**. Mặc định là 30 phút.
2. Mở lần chạy vừa tạo và chọn job **idroid**. Bước **Chạy iDroid, chuẩn bị firmware và mở tunnel** hiển thị log Docker trong lúc tải và giải nén firmware.
3. Khi cổng 8080 sẵn sàng, mở bước **Log trực tiếp**. Truy cập URL `https://….trycloudflare.com` trong log. Dòng thông báo `iDroid` xuất hiện khi `/api/status` phản hồi qua tunnel. iOS có thể mất thêm vài phút để khởi động.
4. Theo dõi log `[iDroid]` và `[cloudflared]` tại bước này. Chọn **Cancel workflow** để dừng sớm. Bạn có thể đóng tab GitHub mà không làm gián đoạn phiên.

> **Quyền truy cập:** Bất kỳ ai có URL đều có thể xem và điều khiển iDroid trong phiên. Giữ repo ở chế độ riêng tư, không chia sẻ URL hay log khi phiên đang chạy và tránh nhập thông tin nhạy cảm.

## Tài nguyên và dữ liệu

- Workflow chỉ chạy thủ công, mỗi lần một phiên. Thời gian phiên được tính từ khi kiểm tra tunnel thành công. Toàn bộ thời gian chạy job đều tính vào hạn mức GitHub Actions của repo riêng tư.
- Mỗi job dùng máy ảo mới. Image `ghcr.io/tiann/idroid:latest` tự tải khoảng 11 GB firmware từ Apple. iDroid khuyến nghị khoảng 40 GB đĩa trống và 8 GB RAM. Nếu thiếu chỗ, workflow dọn các bộ SDK không dùng trên máy ảo tạm của job.
- Docker chạy nền với `--platform linux/arm64`, `--security-opt seccomp=unconfined` và volume `idroid-data:/data`. Khi job kết thúc, tunnel đóng và dữ liệu trong volume mất cùng máy ảo. Lần chạy sau có URL mới.
