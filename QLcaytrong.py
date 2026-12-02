import json
import os
from datetime import datetime

# ==============================================================================
# CẤU HÌNH NGƯỠNG SINH HỌC CHUẨN CỦA CÂY DÂU TÂY (KHỚP VỚI MỤC 2.3 CỦA BÁO CÁO)
# ==============================================================================
THRESHOLDS = {
    "ph_min": 5.5,
    "ph_max": 6.5,
    "moisture_min": 60.0,     # Dưới 60% -> Cần tưới nước
    "moisture_opt": 75.0,     # Ngưỡng tối ưu để tính lượng nước tưới
    "temp_min": 15.0,
    "temp_max": 28.0,
    "leaf_spot_alert": 15.0   # Từ 15% diện tích lá biến đổi sắc tố -> Cảnh báo bệnh
}

HISTORY_FILE = "lich_su_hoat_dong.json"


# ==============================================================================
# CÁC HÀM CHỨC NĂNG CỐT LÕI CỦA HỆ THỐNG AI-IoT
# ==============================================================================
def chuan_doan_benh(ty_le_dom_la: float, do_am_khong_khi: float) -> dict:
    """Chẩn đoán sớm bệnh mốc xám / phấn trắng dựa trên sắc tố lá và ẩm độ."""
    if ty_le_dom_la >= THRESHOLDS["leaf_spot_alert"]:
        if do_am_khong_khi >= 80.0:
            benh = "CẢNH BÁO CAO: Nghi ngờ bệnh Mốc xám (Botrytis cinerea) do ẩm độ cao"
        else:
            benh = "CẢNH BÁO: Nghi ngờ bệnh Phấn trắng / Đốm lá"
        hanh_dong = "Khoanh vùng tọa độ & phun chế phẩm sinh học cục bộ (25ml)"
        co_benh = True
    elif ty_le_dom_la >= 5.0:
        benh = "THEO DÕI: Lá có dấu hiệu biến đổi sắc tố nhẹ"
        hanh_dong = "Tăng tần suất chụp ảnh giám sát, chưa cần phun thuốc"
        co_benh = False
    else:
        benh = "AN TOÀN: Cây dâu tây khỏe mạnh"
        hanh_dong = "Không cần xử lý thuốc"
        co_benh = False

    return {"co_benh": co_benh, "ket_luan": benh, "hanh_dong": hanh_dong}


def kiem_tra_tuoi_nuoc(do_am_dat: float, ph_dat: float) -> dict:
    """Quyết định tưới nước theo phân khu (Micro-zoning) và kiểm tra pH."""
    if do_am_dat < THRESHOLDS["moisture_min"]:
        luong_nuoc = round((THRESHOLDS["moisture_opt"] - do_am_dat) * 0.12, 2)
        quyet_dinh = f"CẦN TƯỚI NƯỚC: Mở van tưới nhỏ giọt {luong_nuoc} Lít (ngắt khi đạt 75%)"
        can_tuoi = True
    elif do_am_dat > 85.0:
        luong_nuoc = 0.0
        quyet_dinh = "CẢNH BÁO DƯ ẨM: Ngắt toàn bộ van tưới để tránh thối rễ dâu"
        can_tuoi = False
    else:
        luong_nuoc = 0.0
        quyet_dinh = "KHÔNG CẦN TƯỚI: Độ ẩm giá thể đang ở mức tối ưu"
        can_tuoi = False

    # Kiểm tra thêm độ pH giá thể
    if ph_dat < THRESHOLDS["ph_min"]:
        ghi_chu_ph = f"pH thấp ({ph_dat}) -> Đề xuất bổ sung vôi nâng pH về 5.5 - 6.5"
    elif ph_dat > THRESHOLDS["ph_max"]:
        ghi_chu_ph = f"pH cao ({ph_dat}) -> Đề xuất bổ sung chất hạ pH về 5.5 - 6.5"
    else:
        ghi_chu_ph = f"pH đạt chuẩn ({ph_dat})"

    return {
        "can_tuoi": can_tuoi,
        "luong_nuoc_lit": luong_nuoc,
        "quyet_dinh": quyet_dinh,
        "danh_gia_ph": ghi_chu_ph
    }


def kiem_tra_thu_hoach(mau_trai: str) -> dict:
    """Phân loại 4 giai đoạn độ chín vỏ trái (Xanh -> Trắng -> Hồng -> Đỏ)."""
    mau = mau_trai.strip().lower()
    if mau in ["4", "do", "đỏ"]:
        return {
            "can_thu_hoach": True,
            "giai_doan": "Giai đoạn 4 - Đỏ (Chín chuẩn)",
            "quyet_dinh": "CẦN THU HOẠCH NGAY: Đưa vào Bản đồ thu hoạch (Harvesting Heatmap)"
        }
    elif mau in ["3", "hong", "hồng"]:
        return {
            "can_thu_hoach": False,
            "giai_doan": "Giai đoạn 3 - Hồng (Cận chín)",
            "quyet_dinh": "CHƯA THU HOẠCH: Dự kiến đạt chuẩn thu hoạch sau 1 - 2 ngày"
        }
    elif mau in ["2", "trang", "trắng"]:
        return {
            "can_thu_hoach": False,
            "giai_doan": "Giai đoạn 2 - Trắng (Đang phát triển)",
            "quyet_dinh": "CHƯA THU HOẠCH: Tiếp tục duy trì chế độ dinh dưỡng"
        }
    else:
        return {
            "can_thu_hoach": False,
            "giai_doan": "Giai đoạn 1 - Xanh (Quả non)",
            "quyet_dinh": "CHƯA THU HOẠCH: Chờ quả phát triển"
        }


def luu_lich_su(ban_ghi: dict):
    """Lưu lịch sử hoạt động (Audit Logging) vào tệp JSON cục bộ."""
    danh_sach = []
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            try:
                danh_sach = json.load(f)
            except json.JSONDecodeError:
                danh_sach = []

    danh_sach.append(ban_ghi)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(danh_sach, f, ensure_ascii=False, indent=4)


def xem_lich_su():
    """Hiển thị toàn bộ lịch sử đã lưu."""
    print("\n" + "=" * 65)
    print("LỊCH SỬ HOẠT ĐỘNG HỆ THỐNG (AUDIT LOGS)")
    print("=" * 65)
    if not os.path.exists(HISTORY_FILE):
        print("Chưa có dữ liệu lịch sử nào được lưu.")
        return

    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        danh_sach = json.load(f)

    for idx, item in enumerate(danh_sach, start=1):
        print(f"\n--- Lần ghi #{idx} | Thời gian: {item['thoi_gian']} | Khu vực: {item['khu_vuc']} ---")
        print(f"  • Thông số nhập: Ẩm đất={item['du_lieu_vao']['do_am_dat']}%, "
              f"Ẩm KK={item['du_lieu_vao']['do_am_khong_khi']}%, "
              f"pH={item['du_lieu_vao']['ph']}, "
              f"Đốm lá={item['du_lieu_vao']['ty_le_dom_la']}%, "
              f"Màu trái={item['du_lieu_vao']['mau_trai']}")
        print(f"  • Bệnh hại:   {item['ket_qua']['benh']}")
        print(f"  • Tưới nước:  {item['ket_qua']['tuoi_nuoc']} ({item['ket_qua']['ph']})")
        print(f"  • Thu hoạch:  {item['ket_qua']['thu_hoach']}")


# ==============================================================================
# GIAO DIỆN NHẬP DỮ LIỆU THỦ CÔNG & CHẠY DEMO
# ==============================================================================
def xu_ly_va_in_ket_qua(khu_vuc, do_am_dat, do_am_khong_khi, ph, ty_le_dom_la, mau_trai):
    kq_benh = chuan_doan_benh(ty_le_dom_la, do_am_khong_khi)
    kq_tuoi = kiem_tra_tuoi_nuoc(do_am_dat, ph)
    kq_thu_hoach = kiem_tra_thu_hoach(mau_trai)

    print("\n" + "-" * 65)
    print(f"KẾT QUẢ PHÂN TÍCH EDGE AI - PHÂN KHU: {khu_vuc}")
    print("-" * 65)
    print(f"1. Chẩn đoán bệnh: {kq_benh['ket_luan']}")
    print(f"   -> Đề xuất:     {kq_benh['hanh_dong']}")
    print(f"2. Chế độ tưới:    {kq_tuoi['quyet_dinh']}")
    print(f"   -> Giá thể:     {kq_tuoi['danh_gia_ph']}")
    print(f"3. Thu hoạch:      {kq_thu_hoach['giai_doan']}")
    print(f"   -> Quyết định:  {kq_thu_hoach['quyet_dinh']}")
    print("-" * 65)

    # Tự động lưu vào lịch sử
    ban_ghi = {
        "thoi_gian": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "khu_vuc": khu_vuc,
        "du_lieu_vao": {
            "do_am_dat": do_am_dat,
            "do_am_khong_khi": do_am_khong_khi,
            "ph": ph,
            "ty_le_dom_la": ty_le_dom_la,
            "mau_trai": mau_trai
        },
        "ket_qua": {
            "benh": kq_benh["ket_luan"],
            "tuoi_nuoc": kq_tuoi["quyet_dinh"],
            "ph": kq_tuoi["danh_gia_ph"],
            "thu_hoach": kq_thu_hoach["quyet_dinh"]
        }
    }
    luu_lich_su(ban_ghi)
    print(f"[✓] Đã tự động lưu kết quả vào tệp lịch sử '{HISTORY_FILE}'.")


def main():
    while True:
        print("\n" + "=" * 65)
        print("DEMO HỆ THỐNG AI-IoT QUẢN LÝ DÂU TÂY (NHẬP DỮ LIỆU THỦ CÔNG)")
        print("=" * 65)
        print("1. Nhập thông số thủ công từ bàn phím để phân tích")
        print("2. Chạy nhanh kịch bản mẫu (Đất khô + Có dấu hiệu bệnh + Trái đỏ)")
        print("3. Xem lại toàn bộ lịch sử hoạt động đã lưu")
        print("0. Thoát chương trình")

        lua_chon = input("\nChọn chức năng (0-3): ").strip()

        if lua_chon == "1":
            try:
                khu_vuc = input("Nhập tên phân khu/luống dâu (VD: Luống A1): ").strip() or "Luống A1"
                do_am_dat = float(input("Nhập độ ẩm đất/giá thể (% - chuẩn 60-75): "))
                do_am_khong_khi = float(input("Nhập độ ẩm không khí (% - VD: 75): "))
                ph = float(input("Nhập độ pH giá thể (chuẩn 5.5-6.5): "))
                ty_le_dom_la = float(input("Nhập tỷ lệ đốm bất thường trên lá (% - VD: 5 hoặc 20): "))
                print("Chọn màu vỏ trái dâu (1: Xanh | 2: Trắng | 3: Hồng | 4: Đỏ):")
                mau_trai = input("Nhập số (1-4) hoặc tên màu: ").strip()

                xu_ly_va_in_ket_qua(khu_vuc, do_am_dat, do_am_khong_khi, ph, ty_le_dom_la, mau_trai)
            except ValueError:
                print("\n[!] Lỗi: Vui lòng nhập đúng định dạng số cho các thông số đo!")

        elif lua_chon == "2":
            print("\nĐang nạp dữ liệu giả lập cho Luống B2...")
            xu_ly_va_in_ket_qua(
                khu_vuc="Luống B2 (Mẫu Demo)",
                do_am_dat=52.0,
                do_am_khong_khi=85.0,
                ph=5.2,
                ty_le_dom_la=18.5,
                mau_trai="Đỏ"
            )

        elif lua_chon == "3":
            xem_lich_su()

        elif lua_chon == "0":
            print("Đã thoát chương trình demo.")
            break
        else:
            print("Lựa chọn không hợp lệ, vui lòng chọn lại.")


if __name__ == "__main__":
    main()