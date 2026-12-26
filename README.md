<img src="noosmouse.ico" width="96" alt="">

# noosmouse

Điều khiển chuột hoàn toàn bằng bàn phím, cho Windows 10 (2004 trở lên) và Windows 11, 64-bit.

## Tải về và chạy

1. Tải **`noosmouse.exe`** ở trang [Releases](../../releases/latest). Không cần cài đặt, không cần Python.
2. Bấm đúp để chạy. Nếu Windows báo "Windows protected your PC" (vì app chưa có chữ ký số), chọn **More info**, rồi **Run anyway**.
3. Chạm phím **Ctrl phải**. Vòng đỏ hiện quanh con trỏ là đã bật; chạm lần nữa để tắt.

Để xem hướng dẫn hoặc thoát, bấm icon noosmouse cạnh đồng hồ (có thể nằm sau mũi tên `^`).

Muốn app tự chạy cùng Windows: bấm `Win+R`, gõ `shell:startup`, rồi đặt shortcut của `noosmouse.exe` vào thư mục vừa mở.

## Phím

| Phím | Việc |
|---|---|
| Mũi tên | Di con trỏ. Giữ `R` để nhanh hơn, `F` để chậm hơn |
| `Q` `W` `E` | Chuột trái, giữa, phải. `Q` `Q` là click đúp, giữ là kéo |
| `A` | Gắn nhãn các nút và liên kết; gõ nhãn để click |
| `D` | Gắn nhãn theo hình, khi `A` tìm thiếu |
| `T` | Tìm chữ trên màn hình; mũi tên để chọn, `Enter` để click |
| `Tab` | Hiện lưới; gõ hai chữ của ô để tới đó |
| `X` | Chia màn hình làm 9 rồi thu hẹp dần |
| `Space` | Giữ để hiện bản đồ thu nhỏ; thả là tới nơi |
| `S` | Sang màn hình kế bên |
| `V` / `G` | Nhớ vị trí này / tới vị trí đã nhớ |
| `PageUp` `PageDown` `Home` `End` | Cuộn lên, xuống, trái, phải |
| `Alt+1` | Mở kính lúp. `1` `2` `3` đổi cỡ, giữ `Z` để kính đứng yên, `Esc` để đóng |
| `F12` | Thoát hẳn, khi đang bật chế độ chuột |

App cần tổ hợp `Alt+1`. Nếu app khác đang dùng tổ hợp này, noosmouse sẽ báo và không chạy.

noosmouse không lưu phím bạn gõ và không kết nối mạng.

## Tự đóng gói

Cần Python 3.13. Lệnh sau chạy test, tạo `dist\noosmouse.exe`, rồi cài và mở app trên máy bạn:

```
powershell -ExecutionPolicy Bypass -File build.ps1
```
