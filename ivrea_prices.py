import tkinter as tk
from tkinter import ttk, messagebox
import requests
from bs4 import BeautifulSoup
import threading
import time
import re
from datetime import datetime

URL = "https://www.lacomiqueria.com.ar/manga-v-z/vagabond/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
REFRESH_INTERVAL = 300  # 5 minutes

class IvreaVagabondPrices:
    def __init__(self, root):
        self.root = root
        self.root.title("Vagabond - Precios Ivrea / La Comiqueria")
        self.root.geometry("700x600")
        self.root.minsize(500, 400)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=28)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        top_frame = ttk.Frame(root, padding=10)
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Vagabond - Precios en Tiempo Real", font=("Segoe UI", 14, "bold")).pack(side=tk.LEFT)

        self.status_label = ttk.Label(root, text="Iniciando...", font=("Segoe UI", 9))
        self.status_label.pack(fill=tk.X, padx=10)

        btn_frame = ttk.Frame(root, padding=(10, 0, 10, 5))
        btn_frame.pack(fill=tk.X)

        self.refresh_btn = ttk.Button(btn_frame, text="Actualizar Ahora", command=self.manual_refresh)
        self.refresh_btn.pack(side=tk.LEFT)

        self.auto_refresh_var = tk.BooleanVar(value=True)
        self.auto_refresh_cb = ttk.Checkbutton(
            btn_frame, text="Auto-actualizar (5 min)", variable=self.auto_refresh_var
        )
        self.auto_refresh_cb.pack(side=tk.LEFT, padx=(10, 0))

        self.last_update_label = ttk.Label(btn_frame, text="", font=("Segoe UI", 9))
        self.last_update_label.pack(side=tk.RIGHT)

        columns = ("#", "Volumen", "Nombre", "Precio")
        self.tree = ttk.Treeview(root, columns=columns, show="headings", selectmode="browse")

        self.tree.heading("#", text="#")
        self.tree.heading("Volumen", text="Volumen")
        self.tree.heading("Nombre", text="Nombre")
        self.tree.heading("Precio", text="Precio")

        self.tree.column("#", width=40, minwidth=30, anchor=tk.CENTER)
        self.tree.column("Volumen", width=80, minwidth=60, anchor=tk.CENTER)
        self.tree.column("Nombre", width=250, minwidth=150)
        self.tree.column("Precio", width=100, minwidth=80, anchor=tk.E)

        scrollbar = ttk.Scrollbar(root, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=(0, 10))
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 10), pady=(0, 10))

        self.running = True
        self.refresh_thread = None
        self.start_auto_refresh()

    def parse_products(self, html):
        soup = BeautifulSoup(html, "lxml")
        items = soup.select(".js-item-product.js-masonry-grid-item.item-container")
        products = []
        for item in items:
            name_el = item.select_one(".js-item-name.h2.item-name")
            price_el = item.select_one(".js-price-display.price.item-price")
            link_el = item.select_one("a[href*=productos]")
            name = name_el.get_text(strip=True) if name_el else ""
            price = price_el.get_text(strip=True) if price_el else ""
            href = link_el.get("href", "") if link_el else ""
            if name:
                vol_match = re.search(r"(\d+)", name)
                vol_num = int(vol_match.group(1)) if vol_match else 0
                products.append((vol_num, name, price, href))
        products.sort(key=lambda x: x[0])
        return products

    def fetch_prices(self):
        try:
            r = requests.get(URL, headers=HEADERS, timeout=30)
            r.encoding = "utf-8"
            if r.status_code == 200:
                return self.parse_products(r.text)
            else:
                raise Exception(f"HTTP {r.status_code}")
        except Exception as e:
            raise Exception(f"Error al conectar: {e}")

    def update_table(self, products):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for i, (vol_num, name, price, href) in enumerate(products, 1):
            self.tree.insert("", tk.END, values=(i, f"#{vol_num:02d}", name, price))

    def manual_refresh(self):
        self.refresh_btn.config(state=tk.DISABLED, text="Actualizando...")
        thread = threading.Thread(target=self._do_refresh, daemon=True)
        thread.start()

    def _do_refresh(self):
        try:
            products = self.fetch_prices()
            self.root.after(0, self.update_table, products)
            now = datetime.now().strftime("%H:%M:%S")
            self.root.after(0, lambda: self.last_update_label.config(text=f"Ultima actualizacion: {now}"))
            self.root.after(0, lambda: self.status_label.config(text=f"Listo - {len(products)} tomos encontrados"))
        except Exception as e:
            self.root.after(0, lambda: self.status_label.config(text=str(e)))
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
        finally:
            self.root.after(0, lambda: self.refresh_btn.config(state=tk.NORMAL, text="Actualizar Ahora"))

    def auto_refresh_loop(self):
        while self.running:
            if self.auto_refresh_var.get():
                try:
                    products = self.fetch_prices()
                    self.root.after(0, self.update_table, products)
                    now = datetime.now().strftime("%H:%M:%S")
                    self.root.after(0, lambda: self.last_update_label.config(text=f"Ultima actualizacion: {now}"))
                    self.root.after(0, lambda: self.status_label.config(text=f"Listo - {len(products)} tomos encontrados"))
                except Exception as e:
                    self.root.after(0, lambda: self.status_label.config(text=str(e)))
            for _ in range(REFRESH_INTERVAL):
                if not self.running:
                    return
                time.sleep(1)

    def start_auto_refresh(self):
        self.refresh_thread = threading.Thread(target=self.auto_refresh_loop, daemon=True)
        self.refresh_thread.start()

    def on_close(self):
        self.running = False
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = IvreaVagabondPrices(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()
