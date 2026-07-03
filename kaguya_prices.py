import tkinter as tk
from tkinter import ttk, messagebox
import requests
from bs4 import BeautifulSoup
import threading
import time
import re
import io
from datetime import datetime
from PIL import Image, ImageTk

BASE_URL = "https://tiendapanini.com.ar/planet-manga/love-is-war"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
REFRESH_INTERVAL = 300

class KaguyaPrices:
    def __init__(self, root):
        self.root = root
        self.root.title("Kaguya-sama: Love Is War - Precios Panini")
        self.root.geometry("950x650")
        self.root.minsize(800, 500)

        self.cover_images = {}
        self.selected_cover_url = None

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=28)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        main_frame = ttk.Frame(root)
        main_frame.pack(fill=tk.BOTH, expand=True)

        left_frame = ttk.Frame(main_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        top_frame = ttk.Frame(left_frame, padding=10)
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Kaguya-sama: Love Is War", font=("Segoe UI", 14, "bold")).pack(side=tk.LEFT)

        self.status_label = ttk.Label(left_frame, text="Iniciando...", font=("Segoe UI", 9))
        self.status_label.pack(fill=tk.X, padx=10)

        btn_frame = ttk.Frame(left_frame, padding=(10, 0, 10, 5))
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

        columns = ("#", "Volumen", "Precio", "Stock")
        self.tree = ttk.Treeview(left_frame, columns=columns, show="headings", selectmode="browse")

        self.tree.heading("#", text="#")
        self.tree.heading("Volumen", text="Volumen")
        self.tree.heading("Precio", text="Precio")
        self.tree.heading("Stock", text="Stock")

        self.tree.column("#", width=40, minwidth=30, anchor=tk.CENTER)
        self.tree.column("Volumen", width=280, minwidth=200)
        self.tree.column("Precio", width=120, minwidth=80, anchor=tk.E)
        self.tree.column("Stock", width=100, minwidth=80, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=(0, 10))
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 10), pady=(0, 10))

        right_frame = ttk.Frame(main_frame, width=220)
        right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 10), pady=10)
        right_frame.pack_propagate(False)

        ttk.Label(right_frame, text="Portada", font=("Segoe UI", 10, "bold")).pack(pady=(0, 5))

        self.cover_label = ttk.Label(right_frame)
        self.cover_label.pack(expand=True, fill=tk.BOTH)

        self.cover_name_label = ttk.Label(right_frame, text="Selecciona un volumen", font=("Segoe UI", 9), wraplength=200)
        self.cover_name_label.pack(pady=(5, 0))

        self.products_data = []

        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        self.running = True
        self.refresh_thread = None
        self.start_auto_refresh()

    def parse_products(self, html):
        soup = BeautifulSoup(html, "lxml")
        products = []

        items = soup.select("li.item.product.product-item")
        if not items:
            items = soup.select("[class*=product-item]")

        for item in items:
            name_el = item.select_one(".product-item-link")
            price_el = item.select_one(".price")
            action_el = item.select_one(".actions-primary button, .actions-primary a")
            img_el = item.select_one("img")

            name = name_el.get_text(strip=True) if name_el else ""
            price = price_el.get_text(strip=True) if price_el else ""
            cover_url = img_el.get("src", "") if img_el else ""

            stock_text = "Agotado"
            if action_el:
                btn_text = action_el.get_text(strip=True)
                if "avisame" in btn_text.lower():
                    stock_text = "Agotado"
                else:
                    stock_text = "Disponible"

            if name:
                vol_match = re.search(r"(?:N\.?\s*|#)(\d+)", name)
                vol_num = int(vol_match.group(1)) if vol_match else 0
                price_clean = price.replace("\xa0", " ").replace("$�", "$").strip() if price else price
                products.append((vol_num, name, price_clean, stock_text, cover_url))

        products.sort(key=lambda x: x[0])
        return products

    def fetch_prices(self):
        all_products = []
        for page in [1, 2, 3]:
            try:
                url = f"{BASE_URL}?p={page}"
                r = requests.get(url, headers=HEADERS, timeout=30)
                r.encoding = "utf-8"
                if r.status_code == 200:
                    products = self.parse_products(r.text)
                    all_products.extend(products)
                else:
                    raise Exception(f"HTTP {r.status_code}")
            except Exception as e:
                raise Exception(f"Error en página {page}: {e}")
            time.sleep(1)

        all_products.sort(key=lambda x: x[0])
        seen = set()
        unique = []
        for p in all_products:
            if p[0] not in seen:
                seen.add(p[0])
                unique.append(p)
        return unique

    def update_table(self, products):
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.products_data = products
        for i, (vol_num, name, price, stock, cover_url) in enumerate(products, 1):
            tags = ()
            self.tree.insert("", tk.END, values=(i, name, price, stock), tags=tags)

    def on_select(self, event):
        selection = self.tree.selection()
        if not selection:
            return
        row_id = selection[0]
        idx = self.tree.index(row_id)
        if idx < len(self.products_data):
            vol_num, name, price, stock, cover_url = self.products_data[idx]
            self.cover_name_label.config(text=name)
            self.load_cover(cover_url)

    def load_cover(self, url):
        if not url:
            self.cover_label.config(image="")
            return
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            img_data = r.content
            pil_img = Image.open(io.BytesIO(img_data))
            max_w, max_h = 200, 300
            pil_img.thumbnail((max_w, max_h), Image.LANCZOS)
            tk_img = ImageTk.PhotoImage(pil_img)
            self.cover_label.config(image=tk_img)
            self.cover_label.image = tk_img
        except Exception:
            self.cover_label.config(image="")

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
    app = KaguyaPrices(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()
