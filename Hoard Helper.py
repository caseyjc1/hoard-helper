import os
import csv
import json
import datetime
import re
import base64
import requests
import threading
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# --- PERSISTENT CONSOLE WRAPPER ---
def main():
    print("--- Hoard Helper Pro: Startup Check ---")
    
    # Check Dependencies
    dependencies_ok = True
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
        print("[OK] Pillow installed.")
    except ImportError:
        print("[ERROR] Pillow NOT installed. Run: pip install Pillow")
        dependencies_ok = False

    try:
        import fitz 
        print("[OK] PyMuPDF (fitz) installed.")
    except ImportError:
        print("[ERROR] PyMuPDF NOT installed. Run: pip install pymupdf")
        dependencies_ok = False

    try:
        import requests
        print("[OK] Requests installed.")
    except ImportError:
        print("[ERROR] Requests NOT installed. Run: pip install requests")
        dependencies_ok = False

    if not dependencies_ok:
        print("\nFix the errors above then restart.")
        input("Press ENTER to exit...")
        return

    # Check for Fonts
    font1 = "IMFellEnglishSC-Regular.ttf"
    font2 = "IMFellDoublePica-Italic.ttf"
    if not os.path.exists(font1) or not os.path.exists(font2):
        print(f"\n[WARNING] Fonts ({font1}, {font2}) not found in this folder.")
        print("The app will open, but the Card Generator will crash when run.")

    print("Launching GUI...")
    root = tk.Tk()
    app = HoardHelperPro(root)
    root.mainloop()

# --- APP LOGIC ---

SETTINGS_FILE = "hoard_helper_settings.json"

DEFAULT_CARD_PROFILES = {
    "Standard": {
        "margin_top": 45, "line_spacing": 22, "margin_bottom": 20, "v_shift": 30,
        "size_heading": 102, "size_content": 68, "size_date": 72, "content_width": 735
    }
}

DEFAULT_SETTINGS = {
    "card_profiles": DEFAULT_CARD_PROFILES,
    "current_card_profile": "Standard",
    "imgbb_key": "",
    "mm_px_ratio": 50.0,
    "gen_img_dir": "", "gen_bg": "", "gen_out": "",
    "pdf_temp": "", "pdf_src": "", "pdf_out": "",
    "comp_coins": "", "comp_cards": "", "comp_csv": "", "comp_bg": "", "comp_out": "",
    "up_csv": "", "up_dir": "", "up_out": ""
}

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                data = json.load(f)
                return {**DEFAULT_SETTINGS, **data}
        except: return DEFAULT_SETTINGS
    return DEFAULT_SETTINGS

def save_settings(settings):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=4)

def sanitize_filename(filename):
    return re.sub(r'[\\/*?:"<>|]', "", str(filename)).strip()

class HoardHelperPro:
    def __init__(self, root):
        self.root = root
        self.root.title("Hoard Helper Pro v1.4")
        self.root.geometry("850x920")
        self.settings = load_settings()
        
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.tab_gen = ttk.Frame(self.notebook)
        self.tab_pdf = ttk.Frame(self.notebook)
        self.tab_comp = ttk.Frame(self.notebook)
        self.tab_up = ttk.Frame(self.notebook)
        
        self.notebook.add(self.tab_gen, text="1. Card Generator")
        self.notebook.add(self.tab_pdf, text="2. PDF Formatter")
        self.notebook.add(self.tab_comp, text="3. Product Compositor")
        self.notebook.add(self.tab_up, text="4. Shopify Uploader")
        
        self.setup_generator_ui()
        self.setup_pdf_ui()
        self.setup_compositor_ui()
        self.setup_uploader_ui()

    def create_path_row(self, parent, label, var, is_folder, settings_key, row):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(parent, textvariable=var, width=50).grid(row=row, column=1, padx=5, pady=2)
        btn_frame = ttk.Frame(parent)
        btn_frame.grid(row=row, column=2, padx=5)
        ttk.Button(btn_frame, text="Browse", width=8, command=lambda: self.browse(var, is_folder)).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="Set Default", width=10, command=lambda: self.save_default(settings_key, var.get())).pack(side="left", padx=2)

    def browse(self, var, is_folder):
        p = filedialog.askdirectory() if is_folder else filedialog.askopenfilename()
        if p: var.set(p)

    def save_default(self, key, value):
        self.settings[key] = value
        save_settings(self.settings)
        messagebox.showinfo("Success", "Default path saved.")

    def natural_sort_key(self, s):
        nums = re.findall(r'\d+', s)
        return int(nums[-1]) if nums else 0

    # --- TAB 1: CARD GENERATOR ---
    def setup_generator_ui(self):
        parent = self.tab_gen
        self.gen_csv = tk.StringVar()
        self.gen_img_dir = tk.StringVar(value=self.settings.get("gen_img_dir", ""))
        self.gen_bg = tk.StringVar(value=self.settings.get("gen_bg", ""))
        self.gen_out = tk.StringVar(value=self.settings.get("gen_out", ""))

        f_paths = ttk.LabelFrame(parent, text=" Files & Folders ", padding=10)
        f_paths.pack(fill="x", padx=10, pady=5)
        self.create_path_row(f_paths, "CSV Data:", self.gen_csv, False, "gen_csv_last", 0)
        self.create_path_row(f_paths, "Subject Images:", self.gen_img_dir, True, "gen_img_dir", 1)
        self.create_path_row(f_paths, "Card Background:", self.gen_bg, False, "gen_bg", 2)
        self.create_path_row(f_paths, "Output Location:", self.gen_out, True, "gen_out", 3)

        f_prof = ttk.LabelFrame(parent, text=" Spacing & Typography ", padding=10)
        f_prof.pack(fill="x", padx=10, pady=5)
        
        self.prof_var = tk.StringVar(value=self.settings.get("current_card_profile", "Standard"))
        ttk.Label(f_prof, text="Current Profile:").grid(row=0, column=0, sticky="e")
        self.prof_cb = ttk.Combobox(f_prof, textvariable=self.prof_var, values=list(self.settings["card_profiles"].keys()))
        self.prof_cb.grid(row=0, column=1, columnspan=3, sticky="w", padx=5)
        self.prof_cb.bind("<<ComboboxSelected>>", self.sync_gen_profile)

        self.gen_vars = {k: tk.StringVar() for k in DEFAULT_CARD_PROFILES["Standard"].keys()}
        for i, (key, var) in enumerate(self.gen_vars.items()):
            r, c = divmod(i, 2)
            ttk.Label(f_prof, text=key.replace("_", " ").title() + ":").grid(row=r+1, column=c*2, sticky="e", pady=2)
            ttk.Entry(f_prof, textvariable=var, width=10).grid(row=r+1, column=c*2+1, padx=5, pady=2, sticky="w")

        ttk.Button(f_prof, text="Save Settings to Profile", command=self.save_gen_profile).grid(row=5, column=0, columnspan=4, pady=10)
        
        # Fixed: Changed from ttk.Button to tk.Button to allow height
        tk.Button(parent, text="RUN CARD GENERATOR", command=self.start_gen_thread, height=2, bg="#e1e1e1").pack(pady=10)
        self.gen_progress = ttk.Progressbar(parent, orient="horizontal", length=400, mode="determinate")
        self.gen_progress.pack(pady=5)
        self.sync_gen_profile()

    def sync_gen_profile(self, event=None):
        p = self.settings["card_profiles"].get(self.prof_var.get(), DEFAULT_CARD_PROFILES["Standard"])
        for k, var in self.gen_vars.items(): var.set(str(p.get(k, 0)))

    def save_gen_profile(self):
        name = self.prof_var.get()
        try:
            self.settings["card_profiles"][name] = {k: int(v.get()) for k, v in self.gen_vars.items()}
            self.settings["current_card_profile"] = name
            save_settings(self.settings)
            messagebox.showinfo("Saved", f"Profile '{name}' updated.")
        except: messagebox.showerror("Error", "Inputs must be numbers.")

    def start_gen_thread(self):
        threading.Thread(target=self.run_card_gen, daemon=True).start()

    def run_card_gen(self):
        from PIL import Image, ImageDraw, ImageFont, ImageResampling
        try:
            p = {k: int(v.get()) for k, v in self.gen_vars.items()}
            f_head = ImageFont.truetype("IMFellEnglishSC-Regular.ttf", p["size_heading"])
            f_cont = ImageFont.truetype("IMFellDoublePica-Italic.ttf", p["size_content"])
            f_date = ImageFont.truetype("IMFellEnglishSC-Regular.ttf", p["size_date"])
            
            root_out = self.gen_out.get() if self.gen_out.get() else os.getcwd()
            ts = datetime.datetime.now().strftime("Batch_%Y-%m-%d_%H-%M-%S")
            main_folder = os.path.join(root_out, ts)
            trans_folder = os.path.join(main_folder, "Transparent")
            bg_folder = os.path.join(main_folder, "With_Background")
            os.makedirs(trans_folder, exist_ok=True); os.makedirs(bg_folder, exist_ok=True)

            with open(self.gen_csv.get(), mode='r', encoding='utf-8-sig') as f:
                rows = list(csv.DictReader(f))
            
            self.gen_progress["maximum"] = len(rows)
            for i, row in enumerate(rows):
                self.gen_progress["value"] = i + 1
                heading = row.get("Heading", "").strip()
                items = [it.strip() for it in row.get("Content", "").split('+') if it.strip()]
                date_str = row.get("Date", "").strip()
                
                lines, curr = [], []
                for item in items:
                    test = ", ".join(curr + [item]) if curr else item
                    if f_cont.getlength(test) <= p["content_width"]:
                        curr.append(item)
                    else:
                        if len(lines) >= 2: break
                        if curr: lines.append(", ".join(curr))
                        curr = [item]
                if curr and len(lines) < 3: lines.append(", ".join(curr))
                for j in range(len(lines)-1, 0, -1):
                    if len(lines[j].replace(',','').split()) <= 1: lines.pop(j)

                work = Image.new("RGBA", (2000, 572), (0,0,0,0))
                draw = ImageDraw.Draw(work)
                img_name = row.get("Image", "").strip()
                subj_path = None
                if img_name:
                    for f_name in os.listdir(self.gen_img_dir.get()):
                        if os.path.splitext(f_name.lower())[0] == os.path.splitext(img_name.lower())[0]:
                            subj_path = os.path.join(self.gen_img_dir.get(), f_name); break
                if subj_path:
                    subj = Image.open(subj_path).convert("RGBA")
                    subj = subj.resize((265, int(265*(subj.height/subj.width))), ImageResampling.LANCZOS)
                    work.paste(subj, (983-265, (572-subj.height)//2), subj)

                h_h = draw.textbbox((0,0), heading, font=f_head)[3] - draw.textbbox((0,0), heading, font=f_head)[1]
                h_d = draw.textbbox((0,0), date_str, font=f_date)[3] - draw.textbbox((0,0), date_str, font=f_date)[1]
                h_c = (len(lines)*p["size_content"]) + ((len(lines)-1)*p["line_spacing"])
                y = ((572 - (h_h + p["margin_top"] + h_c + p["margin_bottom"] + h_d)) // 2) - p["v_shift"]
                draw.text((1017, y), heading, font=f_head, fill="black")
                y += h_h + p["margin_top"]
                draw.multiline_text((1017, y), "\n".join(lines), font=f_cont, fill="black", spacing=p["line_spacing"])
                y += h_c + p["margin_bottom"]
                draw.text((1017, y), date_str, font=f_date, fill="black")

                bbox = work.getbbox()
                if bbox:
                    crop = work.crop((bbox[0], 0, bbox[2], 572))
                    final = Image.new("RGBA", (1200, 572), (0,0,0,0))
                    final.paste(crop, ((1200-crop.width)//2, 0))
                    fn = sanitize_filename(row.get("File Name", heading) or "Card")
                    final.save(os.path.join(trans_folder, f"{fn}.png"))
                    if os.path.exists(self.gen_bg.get()):
                        bg_img = Image.open(self.gen_bg.get()).convert("RGBA").resize((1200, 572))
                        bg_img.alpha_composite(final); bg_img.save(os.path.join(bg_folder, f"{fn}.png"))
            messagebox.showinfo("Done", f"Generated cards in:\n{main_folder}")
        except Exception as e: messagebox.showerror("Error", str(e))
        finally: self.gen_progress["value"] = 0

    # --- TAB 2: PDF FORMATTER ---
    def setup_pdf_ui(self):
        parent = self.tab_pdf
        self.pdf_temp = tk.StringVar(value=self.settings.get("pdf_temp", ""))
        self.pdf_src = tk.StringVar(value=self.settings.get("pdf_src", ""))
        self.pdf_out = tk.StringVar(value=self.settings.get("pdf_out", ""))
        self.pdf_mode = tk.StringVar(value="44")

        f = ttk.LabelFrame(parent, text=" Template & Card Selection ", padding=10)
        f.pack(fill="x", padx=10, pady=5)
        self.create_path_row(f, "PDF Template:", self.pdf_temp, False, "pdf_temp", 0)
        self.create_path_row(f, "Card Folder/Img:", self.pdf_src, False, "pdf_src", 1)
        self.create_path_row(f, "Output Folder:", self.pdf_out, True, "pdf_out", 2)
        
        m_frame = ttk.Frame(f); m_frame.grid(row=3, column=0, columnspan=3, pady=10)
        ttk.Label(m_frame, text="Mode:").pack(side="left", padx=5)
        ttk.Radiobutton(m_frame, text="44 Unique", variable=self.pdf_mode, value="44").pack(side="left")
        ttk.Radiobutton(m_frame, text="88 Unique", variable=self.pdf_mode, value="88").pack(side="left")
        ttk.Radiobutton(m_frame, text="Single Image Fill", variable=self.pdf_mode, value="single").pack(side="left")
        
        # Fixed height using tk.Button
        tk.Button(parent, text="GENERATE PDF SHEET", command=self.start_pdf_thread, height=2, bg="#e1e1e1").pack(pady=20)

    def start_pdf_thread(self):
        threading.Thread(target=self.run_pdf_formatter, daemon=True).start()

    def run_pdf_formatter(self):
        import fitz
        try:
            doc = fitz.open(self.pdf_temp.get())
            src = self.pdf_src.get()
            imgs = sorted([os.path.join(src, f) for f in os.listdir(src) if f.lower().endswith('.png')], key=self.natural_sort_key) if os.path.isdir(src) else [src]
            mode = self.pdf_mode.get()
            for p_num in range(len(doc)):
                if p_num >= 1 and mode in ["44", "single"]: break
                if p_num >= 2: break
                page = doc[p_num]
                slots = []
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    rects = page.get_image_rects(xref)
                    if rects and (rects[0].width * rects[0].height) < (page.rect.width * page.rect.height * 0.5):
                        slots.append((xref, rects[0]))
                slots.sort(key=lambda x: (round(x[1].y1, 1), round(x[1].x0, 1)))
                for i, (xref, _) in enumerate(slots):
                    idx = (p_num * 44) + i
                    target = imgs[0] if mode == "single" else (imgs[idx] if idx < len(imgs) else None)
                    if target: page.replace_image(xref, filename=target)
            fn = f"Sheet_{datetime.datetime.now().strftime('%H%M%S')}.pdf"
            out_path = os.path.join(self.pdf_out.get() or os.getcwd(), fn)
            doc.save(out_path); doc.close()
            messagebox.showinfo("Success", f"PDF Saved:\n{out_path}")
        except Exception as e: messagebox.showerror("Error", str(e))

    # --- TAB 3: PRODUCT COMPOSITOR ---
    def setup_compositor_ui(self):
        parent = self.tab_comp
        self.comp_coins = tk.StringVar(value=self.settings.get("comp_coins", ""))
        self.comp_cards = tk.StringVar(value=self.settings.get("comp_cards", ""))
        self.comp_csv = tk.StringVar(value=self.settings.get("comp_csv", ""))
        self.comp_bg = tk.StringVar(value=self.settings.get("comp_bg", ""))
        self.comp_out = tk.StringVar(value=self.settings.get("comp_out", ""))
        self.comp_ratio = tk.DoubleVar(value=self.settings.get("mm_px_ratio", 50.0))
        f = ttk.LabelFrame(parent, text=" Batch Inputs & Paths ", padding=10)
        f.pack(fill="x", padx=10, pady=5)
        self.create_path_row(f, "Coin PNGs:", self.comp_coins, True, "comp_coins", 0)
        self.create_path_row(f, "Card PNGs:", self.comp_cards, True, "comp_cards", 1)
        self.create_path_row(f, "Measurements CSV:", self.comp_csv, False, "comp_csv", 2)
        self.create_path_row(f, "Compositor BG:", self.comp_bg, False, "comp_bg", 3)
        self.create_path_row(f, "Output Folder:", self.comp_out, True, "comp_out", 4)
        ttk.Label(f, text="MM to PX Ratio:").grid(row=5, column=0, pady=5)
        ttk.Entry(f, textvariable=self.comp_ratio).grid(row=5, column=1, sticky="w")
        
        # Fixed height using tk.Button
        tk.Button(parent, text="GENERATE COMPOSITES", command=self.start_comp_thread, height=2, bg="#e1e1e1").pack(pady=20)

    def start_comp_thread(self):
        threading.Thread(target=self.run_compositor, daemon=True).start()

    def run_compositor(self):
        from PIL import Image, ImageResampling
        try:
            bg_img = Image.open(self.comp_bg.get()).convert("RGBA")
            coins = sorted([f for f in os.listdir(self.comp_coins.get()) if f.lower().endswith('.png')], key=self.natural_sort_key)
            cards = sorted([f for f in os.listdir(self.comp_cards.get()) if f.lower().endswith('.png')], key=self.natural_sort_key)
            with open(self.comp_csv.get(), mode='r', encoding='utf-8-sig') as f:
                mms = [float(row['mm']) for row in csv.DictReader(f)]
            out = self.comp_out.get() or os.getcwd(); os.makedirs(out, exist_ok=True)
            ratio = self.comp_ratio.get()
            for i in range(min(len(coins), len(cards), len(mms))):
                canvas = bg_img.copy()
                c = Image.open(os.path.join(self.comp_coins.get(), coins[i])).convert("RGBA")
                sz = int(mms[i] * ratio); c = c.resize((sz, sz), ImageResampling.LANCZOS)
                canvas.paste(c, (1000-sz//2, 1000-sz//2), c)
                card = Image.open(os.path.join(self.comp_cards.get(), cards[i])).convert("RGBA")
                canvas.paste(card, (1000-600, 1300), card)
                canvas.convert("RGB").save(os.path.join(out, f"Product_{i+1}.jpg"), quality=95)
            self.settings["mm_px_ratio"] = ratio
            save_settings(self.settings); messagebox.showinfo("Success", "Images Generated.")
        except Exception as e: messagebox.showerror("Error", str(e))

    # --- TAB 4: SHOPIFY UPLOADER ---
    def setup_uploader_ui(self):
        parent = self.tab_up
        self.up_csv = tk.StringVar(value=self.settings.get("up_csv", ""))
        self.up_dir = tk.StringVar(value=self.settings.get("up_dir", ""))
        self.up_out = tk.StringVar(value=self.settings.get("up_out", ""))
        self.up_key = tk.StringVar(value=self.settings.get("imgbb_key", ""))
        f = ttk.LabelFrame(parent, text=" API & File Data ", padding=10)
        f.pack(fill="x", padx=10, pady=5)
        ttk.Label(f, text="ImgBB API Key:").grid(row=0, column=0)
        ttk.Entry(f, textvariable=self.up_key, width=50).grid(row=0, column=1)
        ttk.Button(f, text="Save Key", command=lambda: self.save_default("imgbb_key", self.up_key.get())).grid(row=0, column=2, padx=5)
        self.create_path_row(f, "Shopify CSV:", self.up_csv, False, "up_csv", 1)
        self.create_path_row(f, "Images to Upload:", self.up_dir, True, "up_dir", 2)
        self.create_path_row(f, "CSV Output Loc:", self.up_out, True, "up_out", 3)
        
        # Fixed height using tk.Button
        tk.Button(parent, text="START UPLOAD PROCESS", command=self.start_up_thread, height=2, bg="#e1e1e1").pack(pady=20)

    def start_up_thread(self):
        threading.Thread(target=self.run_uploader, daemon=True).start()

    def run_uploader(self):
        try:
            files = sorted([os.path.join(self.up_dir.get(), f) for f in os.listdir(self.up_dir.get()) if f.lower().endswith(('.jpg', '.png'))], key=self.natural_sort_key)
            key = self.up_key.get()
            if not key: raise Exception("API Key Missing")
            urls = []
            for fp in files:
                with open(fp, "rb") as img:
                    res = requests.post("https://api.imgbb.com/1/upload", data={"key": key, "image": base64.b64encode(img.read())})
                    if res.status_code == 200: urls.append(res.json()['data']['url'])
            with open(self.up_csv.get(), mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f); rows = list(reader); fields = reader.fieldnames
            for i, row in enumerate(rows):
                if i < len(urls): row['Image Src'] = urls[i]
            out_fn = f"Shopify_Ready_{datetime.datetime.now().strftime('%H%M%S')}.csv"
            out_p = os.path.join(self.up_out.get() or os.getcwd(), out_fn)
            with open(out_p, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
            messagebox.showinfo("Success", f"CSV Saved:\n{out_p}")
        except Exception as e: messagebox.showerror("Error", str(e))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nFATAL CRASH DURING BOOT: {e}")
        input("\nPress ENTER to exit...")