"""Yazıcı durumu ve kuyruk tanısı — komut satırından çalıştırın: python yazici_durum.py"""
from printer_send import get_printer_diagnostics

if __name__ == "__main__":
    d = get_printer_diagnostics()
    print("=== Argox Yazıcı Tanısı ===")
    print(f"Yazıcı : {d.get('printer_name')}")
    print(f"Port   : {d.get('port')}")
    print(f"Durum  : {d.get('status_code')} -> {', '.join(d.get('status_flags') or ['Normal'])}")
    print(f"USB    : {'doğrudan erişim var' if d.get('usb_direct_available') else 'pyusb yok veya cihaz yok'}")
    print(f"Kuyruk : {d.get('jobs_count', 0)} iş")
    for j in d.get("jobs", []):
        flags = ", ".join(j.get("status_flags") or [])
        print(f"  #{j['id']}  {j['size']} bayt  [{flags}]  {j.get('document')}")
    if d.get("warnings"):
        print("\nUYARILAR:")
        for w in d["warnings"]:
            print(f"  ! {w}")
        print("\nÇÖZÜM:")
        print("  1. Ayarlar > Bluetooth ve cihazlar > Yazıcılar")
        print("  2. 'Argox OS-214 plus series PPLA' > kuyruğu aç")
        print("  3. Tüm işleri iptal et")
        print("  4. Yazıcıyı kapat-aç (güç düğmesi)")
        print("  5. Web arayüzünden 'Test Yazdır' dene")
    else:
        print("\nKuyruk temiz, yazdırmayı deneyebilirsiniz.")
