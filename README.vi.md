<a id="top"></a>

<div align="center">

<img src="noosmouse.ico" width="96" alt="noosmouse">

<h1>noosmouse</h1>

<p><b>Điều khiển chuột hoàn toàn bằng bàn phím</b></p>

<p>Cho Windows 10 (2004 trở lên) và Windows 11, 64-bit.<br>Không lưu những gì bạn gõ và không kết nối mạng.</p>

<p>
<img src="https://img.shields.io/badge/Windows-10_and_11-0078D4?style=flat-square" alt="Windows 10 and 11">
<img src="https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.13">
<img src="https://img.shields.io/badge/PyInstaller-one_exe-30302f?style=flat-square" alt="PyInstaller one exe">
<img src="https://img.shields.io/badge/network-none-2EAD33?style=flat-square" alt="network none">
</p>

<p>
<a href="#cài-đặt"><b>Tải về</b></a> · <a href="#cách-dùng"><b>Phím</b></a> · <a href="#kiến-trúc"><b>Kiến trúc</b></a> · <a href="#tự-build"><b>Tự build</b></a> · <a href="README.md"><b>English</b></a>
</p>

</div>

---

> **Trạng thái:** v1.2.0. Ứng dụng chưa được ký số. Trợ giúp và thông báo trong ứng dụng bằng tiếng Việt.

> **Tác giả:** [@BlackMatter-egne](https://github.com/BlackMatter-egne)

![Nhãn trên từng nút và link: gõ chữ để bấm](docs/images/labels.png)

| Lưới | Chín phần |
|---|---|
| ![Lưới, mỗi ô có hai chữ cái](docs/images/grid.png) | ![Màn hình chia chín phần](docs/images/nine-parts.png) |

Ảnh chụp thật khi noosmouse chạy trên Windows.

## Tính năng

| Phần | Làm được gì |
|---|---|
| **Con trỏ** | Di chuyển bằng phím mũi tên, nhanh hoặc chậm, qua nhiều màn hình |
| **Nhãn** | Gắn nhãn ngắn lên mọi nút và link; gõ nhãn để bấm |
| **Tìm chữ** | Tìm chữ ở bất kỳ đâu trên màn hình rồi bấm vào |
| **Chọn chữ** | Chọn và sao chép bằng bàn phím, phím giống Vim |
| **Lưới, chia chín, bản đồ** | Ba cách nhảy tới bất kỳ chỗ nào trên màn hình |
| **Nhớ vị trí** | Lưu một chỗ và quay lại |
| **Kính lúp** | Phóng to 2, 4 hoặc 8 lần |

## Kiến trúc

```mermaid
flowchart LR
  keys["Bàn phím"] --> hook["Hook bàn phím"] --> modes["Chế độ chuột"]
  uia["Windows UI Automation"] -- "nút, link, chữ" --> modes
  ocr["Windows OCR"] -- "từ" --> modes
  screen["Ảnh màn hình"] -- "hình vẽ" --> modes
  modes --> overlay["Nhãn, lưới, bản đồ, kính lúp"]
  modes --> mouse["Con trỏ, bấm chuột, clipboard"]
```

| Lớp | Cách làm |
|---|---|
| Ứng dụng | Một file Python, chỉ dùng thư viện chuẩn |
| Truy cập Windows | Gọi Windows API qua `ctypes`, không cần gói ngoài |
| Lớp phủ | Tkinter |
| Đọc màn hình | Ưu tiên UI Automation, Windows OCR cho `T`, phân tích ảnh cho `D` |
| Đóng gói | PyInstaller, một file `noosmouse.exe` |

## Cài đặt

> **Dùng Linux (GNOME)?** Đã có bản đầu tiên với các phím chính: xem [linux/README.md](linux/README.md) (tiếng Anh). Phần dưới đây dành cho Windows.

1. Tải **`noosmouse.exe`** ở trang [Releases](../../releases). Nếu ở đó chưa có phiên bản nào, hãy [tự build](#tự-build). Không phải cài gì, cũng không cần Python.
2. Bấm đúp để chạy. Nếu Windows báo "Windows protected your PC" (ứng dụng chưa được ký số), chọn **More info**, rồi **Run anyway**.
3. Gõ **Ctrl phải**. Vòng đỏ quanh con trỏ nghĩa là đang ở chế độ chuột; gõ lần nữa để tắt.

Muốn xem trợ giúp hoặc thoát, bấm biểu tượng noosmouse cạnh đồng hồ (có thể nằm sau mũi tên `^`).

Muốn chạy cùng Windows: nhấn `Win+R`, nhập `shell:startup`, rồi đặt shortcut tới `noosmouse.exe` vào thư mục vừa mở.

### Tự build

Cần Python 3.13. Lệnh này chạy test, tạo `dist\noosmouse.exe`, rồi cài và mở trên máy bạn:

```
powershell -ExecutionPolicy Bypass -File build.ps1
```

## Cách dùng

| Phím | Tác dụng |
|---|---|
| Mũi tên | Di chuyển con trỏ. Giữ `R` để nhanh hơn, `F` để chậm hơn |
| `Q` `W` `E` | Nút trái, giữa, phải. `Q` `Q` để bấm đúp, giữ để kéo |
| `A` | Gắn nhãn cho nút và link; gõ nhãn để bấm. Nhãn nằm cạnh thứ nó chỉ tới nên vẫn đọc được nội dung |
| `D` | Gắn nhãn theo hình ảnh, khi `A` tìm được quá ít |
| `T` | Tìm chữ trên màn hình; mũi tên để chọn kết quả, `Enter` để bấm |
| `C` | Chọn chữ như trong Vim, ở cửa sổ dưới con trỏ (xem bên dưới) |
| `Tab` | Hiện lưới; gõ hai chữ cái của ô để tới đó |
| `X` | Chia màn hình làm chín phần rồi thu hẹp dần |
| `Space` | Giữ để hiện bản đồ nhỏ; thả ra để tới chỗ đó |
| `S` | Sang màn hình kế tiếp |
| `V` / `G` | Nhớ chỗ này / tới một chỗ đã nhớ |
| `PageUp` `PageDown` `Home` `End` | Cuộn lên, xuống, trái, phải |
| `Alt+1` | Mở kính lúp. `1` `2` `3` đổi độ phóng, giữ `Z` để kính đứng yên |
| `Esc` | Kết thúc thứ đang bật: nhãn, lưới, tìm hoặc chọn chữ, bản đồ, kính lúp. Khi không có gì bật, phím này tới ứng dụng như thường |
| `F12` | Thoát, khi đang ở chế độ chuột |

### Khi đang chọn chữ bằng `C`

| Phím | Tác dụng |
|---|---|
| `H` `J` `K` `L`, `W` `B`, mũi tên | Di chuyển theo từ và dòng |
| `0` / `4` | Đầu / cuối dòng |
| `T` | Tới chữ bạn gõ; mũi tên để sang kết quả khác, `Enter` để dừng ở đó |
| `V` | Đánh dấu chỗ bắt đầu chọn |
| `Y` hoặc `Enter` | Chọn và sao chép (không có `V` thì chỉ một từ) |
| `Esc` | Thoát mà không sao chép |

## Giới hạn

- Bản này dành cho Windows 64-bit. [Bản Linux](linux/README.md) có ít chức năng hơn.
- Ứng dụng cần `Alt+1`. Nếu ứng dụng khác đang dùng tổ hợp này, noosmouse sẽ báo và không chạy.
- Chữ được lấy thẳng từ ứng dụng, đúng như đã viết. Với ứng dụng không hỗ trợ, noosmouse kéo chuột qua chữ để chọn.
- `T` và `D` đọc ảnh màn hình nên có thể bỏ sót hoặc đọc sai.

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| Trợ giúp trong ứng dụng | Bấm biểu tượng noosmouse cạnh đồng hồ |
| [build.ps1](build.ps1) | Test, build, cài và chạy |
| [test_noosmouse.py](test_noosmouse.py) | Các test |

## Đóng góp

Đọc [hướng dẫn đóng góp](https://github.com/Noosforge-Laboratory/.github/blob/main/CONTRIBUTING.vi.md).

Chạy `python test_noosmouse.py` trên Windows trước khi mở pull request.

## Bảo mật

noosmouse không lưu những gì bạn gõ và không kết nối mạng.

Vui lòng không mở issue công khai cho lỗi bảo mật. Đọc [chính sách bảo mật](https://github.com/Noosforge-Laboratory/.github/blob/main/SECURITY.md) (tiếng Anh).

## Giấy phép

Tác giả chưa chọn giấy phép. Khi chưa có file `LICENSE`, mọi quyền thuộc về tác giả.

---

<p align="center"><sub>Thực hiện bởi <b><a href="https://github.com/Noosforge-Laboratory">Noosforge</a></b> · <a href="#top">Về đầu trang ↑</a></sub></p>
