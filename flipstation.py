import sqlite3, tkinter as tk, csv, math, os, webbrowser, urllib.request, urllib.error, threading, re, html, sys, subprocess, shutil, tempfile, queue
from urllib.parse import quote_plus, urlparse
from ebay_client import get_app_token, search_active_listings, save_credentials, load_credentials
from resale_math import calculate_metrics, comparable_status, outlier_indices
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta
from statistics import median, mean
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from version import APP_NAME, VERSION, BUILD_LABEL, UPDATE_REPOSITORY
from updater import check_latest_release, download_verified_release, NoPublishedReleaseError
from maintenance import preview_cache_clear, clear_cache
from inventory import InventoryRepository, STATUSES
from deal_scoring import score_deal
from feed_matching import match_product

APP_DIR = os.path.join(os.getenv('LOCALAPPDATA', os.path.expanduser('~')), 'FlipStation')
os.makedirs(APP_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DIR, 'flipstation.db')

# Aurora-night palette sampled conceptually from the user's northern-lights
# reference: layered midnight/cobalt blues, icy cyan, teal and aurora green,
# with a restrained violet glow. Surfaces stay mid-tone for comfortable reading.
COLORS = {
    'bg':'#0B1220', 'sidebar':'#0E192A', 'panel':'#121F33', 'panel2':'#182A42',
    'text':'#E9F1FC', 'muted':'#91A4BD',
    'green':'#37D6A0', 'red':'#F17486', 'blue':'#39C6F4',
    'line':'#263B56', 'silver':'#D4E2F3', 'success':'#37D6A0',
    'mint':'#123B3A', 'lavender':'#29294A', 'peach':'#202A42',
    'yellow':'#453B25', 'ink':'#F3F7FD', 'white':'#F3F7FD', 'violet':'#9D8CFF'
}

class Store:
    def __init__(self, db_path=DB_PATH):
        self.db = sqlite3.connect(db_path, check_same_thread=False, timeout=15)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA busy_timeout=15000')
        if db_path != ':memory:': self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, sku TEXT, category TEXT, retailer TEXT, url TEXT, buy_price REAL NOT NULL DEFAULT 0, quantity INTEGER NOT NULL DEFAULT 1, fee_pct REAL NOT NULL DEFAULT 13.25, fee_fixed REAL NOT NULL DEFAULT 0, outbound_shipping REAL NOT NULL DEFAULT 0, min_profit REAL NOT NULL DEFAULT 25, min_roi REAL NOT NULL DEFAULT 20, min_comps INTEGER NOT NULL DEFAULT 5, max_comp_age INTEGER NOT NULL DEFAULT 30, condition TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS comps(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, sold_date TEXT NOT NULL, marketplace TEXT NOT NULL, sold_price REAL NOT NULL, buyer_shipping REAL NOT NULL DEFAULT 0, condition TEXT, exact_match INTEGER NOT NULL DEFAULT 1, url TEXT, source_type TEXT NOT NULL DEFAULT 'manual', source_checked_at TEXT, FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS feeds(id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL UNIQUE, enabled INTEGER NOT NULL DEFAULT 1, added_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS feed_items(id INTEGER PRIMARY KEY, feed_id INTEGER NOT NULL, title TEXT NOT NULL, url TEXT, published_at TEXT, summary TEXT, detected_price REAL, seen_at TEXT NOT NULL, UNIQUE(feed_id,url), FOREIGN KEY(feed_id) REFERENCES feeds(id) ON DELETE CASCADE);
        CREATE INDEX IF NOT EXISTS idx_comps_product_date ON comps(product_id,sold_date DESC);
        CREATE INDEX IF NOT EXISTS idx_feed_items_seen ON feed_items(seen_at DESC);
        ''')
        product_columns={row['name'] for row in self.db.execute('PRAGMA table_info(products)')}
        if 'condition' not in product_columns:
            self.db.execute("ALTER TABLE products ADD COLUMN condition TEXT NOT NULL DEFAULT ''")
        comp_columns={row['name'] for row in self.db.execute('PRAGMA table_info(comps)')}
        if 'source_type' not in comp_columns: self.db.execute("ALTER TABLE comps ADD COLUMN source_type TEXT NOT NULL DEFAULT 'manual'")
        if 'source_checked_at' not in comp_columns: self.db.execute('ALTER TABLE comps ADD COLUMN source_checked_at TEXT')
        feed_columns={row['name'] for row in self.db.execute('PRAGMA table_info(feed_items)')}
        for name, definition in [('matched_product_id','INTEGER REFERENCES products(id) ON DELETE SET NULL'),('match_confidence','REAL'),('match_method',"TEXT NOT NULL DEFAULT 'unmatched'"),('match_updated_at','TEXT')]:
            if name not in feed_columns: self.db.execute(f'ALTER TABLE feed_items ADD COLUMN {name} {definition}')
        defaults = {'min_profit':'25','min_roi':'20','min_comps':'5','max_comp_age':'30','auto_mode':'Review only','update_repo':UPDATE_REPOSITORY,'feed_match_threshold':'0.82'}
        for k,v in defaults.items(): self.db.execute('INSERT OR IGNORE INTO settings VALUES (?,?)',(k,v))
        # Upgrade existing installations created before the default update channel existed.
        self.db.execute("UPDATE settings SET value=? WHERE key='update_repo' AND trim(value)=''", (UPDATE_REPOSITORY,))
        self.db.commit()
        self.inventory = InventoryRepository(self.db)
    def setting(self,k): return self.db.execute('SELECT value FROM settings WHERE key=?',(k,)).fetchone()[0]
    def set_setting(self,k,v): self.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(k,str(v))); self.db.commit()
    def products(self): return self.db.execute('SELECT * FROM products ORDER BY id DESC').fetchall()
    def product(self,pid): return self.db.execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
    def add_product(self,vals):
        vals=tuple(vals)
        if len(vals)==14: vals=(*vals,'')
        if len(vals)!=15: raise ValueError('Product details are incomplete.')
        self.db.execute('INSERT INTO products(name,sku,category,retailer,url,buy_price,quantity,fee_pct,fee_fixed,outbound_shipping,min_profit,min_roi,min_comps,max_comp_age,condition,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(*vals,datetime.now().isoformat(timespec='seconds'))); self.db.commit()
    def update_product(self,pid,vals):
        vals=tuple(vals)
        if len(vals)==14: vals=(*vals,'')
        if len(vals)!=15: raise ValueError('Product details are incomplete.')
        self.db.execute('UPDATE products SET name=?,sku=?,category=?,retailer=?,url=?,buy_price=?,quantity=?,fee_pct=?,fee_fixed=?,outbound_shipping=?,min_profit=?,min_roi=?,min_comps=?,max_comp_age=?,condition=? WHERE id=?',(*vals,pid)); self.db.commit()
    def delete_product(self,pid): self.db.execute('DELETE FROM comps WHERE product_id=?',(pid,)); self.db.execute('DELETE FROM products WHERE id=?',(pid,)); self.db.commit()
    def comps(self,pid): return self.db.execute('SELECT * FROM comps WHERE product_id=? ORDER BY sold_date DESC,id DESC',(pid,)).fetchall()
    def add_comp(self,vals):
        vals=tuple(vals)
        if len(vals)==8: vals=(*vals,'manual',datetime.now().isoformat(timespec='seconds'))
        if len(vals)!=10: raise ValueError('Comparable sale fields are incomplete.')
        exists=self.db.execute('''SELECT 1 FROM comps WHERE product_id=? AND sold_date=? AND lower(marketplace)=lower(?) AND sold_price=? AND buyer_shipping=? AND lower(trim(COALESCE(condition,'')))=lower(trim(COALESCE(? ,''))) AND exact_match=? AND COALESCE(url,'')=COALESCE(?,'') LIMIT 1''',(vals[0],vals[1],vals[2],vals[3],vals[4],vals[5],vals[6],vals[7])).fetchone()
        if exists: return False
        self.db.execute('INSERT INTO comps(product_id,sold_date,marketplace,sold_price,buyer_shipping,condition,exact_match,url,source_type,source_checked_at) VALUES (?,?,?,?,?,?,?,?,?,?)',vals); self.db.commit(); return True
    def add_comps_batch(self,rows):
        inserted=0
        with self.db:
            for row in rows:
                exists=self.db.execute('''SELECT 1 FROM comps WHERE product_id=? AND sold_date=? AND lower(marketplace)=lower(?) AND sold_price=? AND buyer_shipping=? AND lower(trim(COALESCE(condition,'')))=lower(trim(COALESCE(? ,''))) AND exact_match=? AND COALESCE(url,'')=COALESCE(?,'') LIMIT 1''',(row[0],row[1],row[2],row[3],row[4],row[5],row[6],row[7])).fetchone()
                if not exists:
                    self.db.execute('INSERT INTO comps(product_id,sold_date,marketplace,sold_price,buyer_shipping,condition,exact_match,url,source_type,source_checked_at) VALUES (?,?,?,?,?,?,?,?,?,?)',(*row,'csv',datetime.now().isoformat(timespec='seconds')))
                    inserted+=1
        return inserted
    def delete_comp(self,cid): self.db.execute('DELETE FROM comps WHERE id=?',(cid,)); self.db.commit()
    def feeds(self): return self.db.execute('SELECT * FROM feeds ORDER BY id DESC').fetchall()
    def add_feed(self,name,url): self.db.execute('INSERT INTO feeds(name,url,added_at) VALUES (?,?,?)',(name,url,datetime.now().isoformat(timespec='seconds'))); self.db.commit()
    def delete_feed(self,fid): self.db.execute('DELETE FROM feed_items WHERE feed_id=?',(fid,)); self.db.execute('DELETE FROM feeds WHERE id=?',(fid,)); self.db.commit()
    def add_feed_item(self,feed_id,title,url,published,summary,price):
        if url and url.strip():
            duplicate=self.db.execute('SELECT 1 FROM feed_items WHERE lower(trim(url))=lower(trim(?)) LIMIT 1',(url,)).fetchone()
            if duplicate: return False
        cur=self.db.execute('INSERT OR IGNORE INTO feed_items(feed_id,title,url,published_at,summary,detected_price,seen_at) VALUES (?,?,?,?,?,?,?)',(feed_id,title,url,published,summary,price,datetime.now().isoformat(timespec='seconds'))); self.db.commit(); return cur.rowcount>0
    def update_feed_match(self,item_id,product_id,confidence,method='automatic'):
        if product_id is not None and not self.product(int(product_id)): raise ValueError('Selected product no longer exists.')
        self.db.execute('UPDATE feed_items SET matched_product_id=?,match_confidence=?,match_method=?,match_updated_at=? WHERE id=?',(product_id,confidence,method,datetime.now().isoformat(timespec='seconds'),item_id)); self.db.commit()
    def feed_items(self): return self.db.execute('''SELECT i.*,f.name AS feed_name,p.name AS matched_product_name FROM feed_items i JOIN feeds f ON f.id=i.feed_id LEFT JOIN products p ON p.id=i.matched_product_id ORDER BY COALESCE(i.published_at,i.seen_at) DESC LIMIT 500''').fetchall()


class NavigationController:
    """Persistent left navigation for the application's page frames."""
    def __init__(self, buttons_parent, content_parent):
        self.buttons_parent=buttons_parent; self.content_parent=content_parent
        self.pages=[]; self.current=None; self.on_change=None

    def add(self, page, text):
        label=text.strip()
        button=tk.Button(self.buttons_parent,text=label,anchor='w',command=lambda target=page:self.select(target),
                         bg=COLORS['sidebar'],fg=COLORS['muted'],activebackground=COLORS['panel2'],activeforeground=COLORS['ink'],
                         relief='flat',bd=0,padx=15,pady=12,cursor='hand2',font=('Segoe UI Semibold',10),takefocus=True)
        button.pack(fill='x',padx=8,pady=2)
        page.place(in_=self.content_parent,x=0,y=0,relwidth=1,relheight=1)
        self.pages.append((page,button))
        if self.current is None: self.select(page)

    def select(self, page):
        for candidate,button in self.pages:
            selected=candidate is page
            button.configure(bg=(COLORS['panel2'] if selected else COLORS['sidebar']),fg=(COLORS['blue'] if selected else COLORS['muted']))
            if selected: candidate.lift()
        self.current=page
        if self.on_change: self.on_change(page)


class FlipStation(tk.Tk):
    def __init__(self):
        super().__init__(); self.store=Store(); self.title(f'{APP_NAME} {BUILD_LABEL} | Reselling Intelligence'); self.geometry('1240x820');
        try: self.iconbitmap(os.path.join(os.path.dirname(__file__),'FlipStation.ico'))
        except Exception: pass
        self.minsize(1080,700); self.configure(bg=COLORS['bg']); self.selected_id=None; self._scan_running=False; self._closing=False; self._ui_queue=queue.Queue()
        self.style=ttk.Style(self); self.style.theme_use('clam')
        self.style.configure('.',font=('Segoe UI',10),background=COLORS['bg'],foreground=COLORS['text'])
        self.style.configure('Treeview',background=COLORS['panel'],fieldbackground=COLORS['panel'],foreground=COLORS['text'],rowheight=39,borderwidth=0,relief='flat',font=('Segoe UI',9))
        self.style.configure('Treeview.Heading',background=COLORS['panel2'],foreground=COLORS['silver'],font=('Segoe UI Semibold',9),padding=(11,13),relief='flat',borderwidth=0)
        self.style.map('Treeview',background=[('selected','#4A4566')],foreground=[('selected',COLORS['ink'])])
        self.style.configure('TNotebook',background=COLORS['bg'],borderwidth=0,relief='flat',tabmargins=(4,7,4,0))
        self.style.configure('TNotebook.Tab',background=COLORS['panel2'],foreground=COLORS['muted'],padding=(17,12),font=('Segoe UI Semibold',9),borderwidth=0,relief='flat')
        self.style.map('TNotebook.Tab',background=[('selected',COLORS['panel'])],foreground=[('selected',COLORS['blue'])],padding=[('selected',(18,13))])
        self.style.configure('TCombobox',fieldbackground=COLORS['panel'],background=COLORS['panel'],foreground=COLORS['text'],arrowcolor=COLORS['blue'],padding=7)
        self.style.map('TCombobox',fieldbackground=[('readonly',COLORS['panel'])],selectbackground=[('readonly',COLORS['panel'])],selectforeground=[('readonly',COLORS['text'])])
        self.style.configure('TEntry',fieldbackground=COLORS['panel'],foreground=COLORS['text'],padding=7)
        self.style.configure('Vertical.TScrollbar',background=COLORS['panel2'],troughcolor=COLORS['bg'],arrowcolor=COLORS['muted'],bordercolor=COLORS['bg'])
        self.build(); self.refresh_all(); self.protocol('WM_DELETE_WINDOW',self.close_app); self.after(30000,self.auto_scan_tick); self.after(150,self._poll_ui_queue); self.after(1200,self.ensure_desktop_shortcut)
    def ensure_desktop_shortcut(self):
        """Refresh the Windows shortcut once per build, including first launch after an older updater."""
        if os.name != 'nt' or self._closing:
            return
        if self.store.setting('shortcut_icon_version') == VERSION:
            return
        script=os.path.join(os.path.dirname(__file__),'Refresh_Desktop_Shortcut.ps1')
        if not os.path.isfile(script):
            return
        def worker():
            python_exe=sys.executable
            if os.path.basename(python_exe).lower() == 'python.exe':
                candidate=os.path.join(os.path.dirname(python_exe),'pythonw.exe')
                if os.path.isfile(candidate): python_exe=candidate
            flags=getattr(subprocess,'CREATE_NO_WINDOW',0x08000000)
            try:
                completed=subprocess.run(
                    ['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                     '-File',script,'-AppDirectory',os.path.dirname(__file__),
                     '-PythonExecutable',python_exe],
                    cwd=os.path.dirname(__file__),capture_output=True,text=True,timeout=30,
                    creationflags=flags,check=False)
                if completed.returncode == 0:
                    self._ui_queue.put(lambda: self.store.set_setting('shortcut_icon_version',VERSION) if not self._closing else None)
            except Exception:
                # Shortcut repair is best-effort and must never prevent the app opening.
                return
        threading.Thread(target=worker,daemon=True,name='FlipStation-shortcut-refresh').start()

    def close_app(self):
        self._closing=True
        try: self.store.db.close()
        finally: self.destroy()
    def label(self,parent,text,**kw):
        return tk.Label(parent,text=text,bg=kw.pop('bg',COLORS['panel']),fg=kw.pop('fg',COLORS['text']),font=kw.pop('font',('Segoe UI',10)),**kw)
    def entry(self,parent,default='',width=18):
        e=tk.Entry(parent,bg=COLORS['panel'],fg=COLORS['text'],insertbackground=COLORS['green'],relief='flat',width=width,font=('Segoe UI',10),bd=0)
        e.insert(0,str(default)); e.configure(highlightthickness=1,highlightbackground=COLORS['line'],highlightcolor=COLORS['blue']); return e
    def btn(self,parent,text,cmd,primary=False):
        bg=COLORS['blue'] if primary else COLORS['panel2']; fg='#071522' if primary else COLORS['ink']
        b=tk.Button(parent,text=text,command=cmd,bg=bg,fg=fg,activebackground=('#6DDCF9' if primary else '#29415D'),activeforeground=fg,relief='flat',bd=0,padx=15,pady=9,cursor='hand2',font=('Segoe UI Semibold',9),highlightthickness=0)
        hover=('#6DDCF9' if primary else '#29415D')
        b.bind('<Enter>',lambda e,w=b,c=hover:w.configure(bg=c)); b.bind('<Leave>',lambda e,w=b,c=bg:w.configure(bg=c))
        return b
    def _page_changed(self,page):
        if hasattr(self,'page_title'):
            names={self.dashboard:'Overview',self.products_tab:'Products',self.comps_tab:'Sold Comparables',self.market_tab:'Market Research',self.scanner_tab:'Deal Scanner',self.inventory_tab:'Inventory',self.settings_tab:'Settings'}
            self.page_title.configure(text=names.get(page,'FlipStation'))
            self.page_subtitle.configure(text=self.page_descriptions.get(page,''))
    def build(self):
        self.configure(bg=COLORS['bg'])
        shell=tk.Frame(self,bg=COLORS['bg']); shell.pack(fill='both',expand=True)
        sidebar=tk.Frame(shell,bg=COLORS['sidebar'],width=218,highlightthickness=1,highlightbackground=COLORS['line']); sidebar.pack(side='left',fill='y'); sidebar.pack_propagate(False)
        side_brand=tk.Frame(sidebar,bg=COLORS['sidebar'],padx=18,pady=22); side_brand.pack(fill='x')
        self.label(side_brand,'FLIPSTATION',bg=COLORS['sidebar'],fg=COLORS['ink'],font=('Segoe UI Semibold',16)).pack(anchor='w')
        self.label(side_brand,'RESALE RESEARCH DESK',bg=COLORS['sidebar'],fg=COLORS['muted'],font=('Segoe UI Semibold',8)).pack(anchor='w',pady=(4,0))
        self.label(sidebar,'WORKSPACE',bg=COLORS['sidebar'],fg=COLORS['muted'],font=('Segoe UI Semibold',8)).pack(anchor='w',padx=19,pady=(17,8))
        nav_items=tk.Frame(sidebar,bg=COLORS['sidebar']); nav_items.pack(fill='x')
        self.label(sidebar,'LOCAL DATA  ·  REVIEW ONLY',bg=COLORS['sidebar'],fg=COLORS['muted'],font=('Segoe UI Semibold',8)).pack(side='bottom',anchor='w',padx=14,pady=16)
        workspace=tk.Frame(shell,bg=COLORS['bg']); workspace.pack(side='left',fill='both',expand=True); self.workspace=workspace
        head=tk.Frame(workspace,bg=COLORS['bg']); head.pack(fill='x',padx=25,pady=(14,8))
        icon_path=os.path.join(os.path.dirname(__file__),'FlipStation_icon.png')
        try:
            self.brand_icon=tk.PhotoImage(file=icon_path).subsample(25,25)
            tk.Label(head,image=self.brand_icon,bg=COLORS['bg']).pack(side='left',padx=(0,12))
        except Exception: pass
        brand=tk.Frame(head,bg=COLORS['bg']); brand.pack(side='left')
        self.page_title=self.label(brand,'Overview',bg=COLORS['bg'],font=('Segoe UI Semibold',21),fg=COLORS['ink']); self.page_title.pack(anchor='w')
        self.page_subtitle=self.label(brand,'Your watchlist, market evidence, and inventory at a glance.',bg=COLORS['bg'],fg=COLORS['muted'],font=('Segoe UI',9)); self.page_subtitle.pack(anchor='w',pady=(2,0))
        head_actions=tk.Frame(head,bg=COLORS['bg']); head_actions.pack(side='right',pady=3)
        self.version_chip=tk.Frame(head_actions,bg=COLORS['lavender'],padx=11,pady=7); self.version_chip.pack(side='left',padx=(0,8))
        self.label(self.version_chip,f'VERSION  {BUILD_LABEL}',bg=COLORS['lavender'],fg='#9BC4FF',font=('Segoe UI Semibold',9)).pack()
        # Dedicated update strip keeps the updater visible at Windows display scaling
        # levels where the compact header actions could otherwise be clipped.
        update_strip=tk.Frame(workspace,bg=COLORS['panel2'],padx=14,pady=9,highlightthickness=1,highlightbackground=COLORS['line'])
        update_strip.pack(fill='x',padx=25,pady=(0,9))
        self.update_button=self.btn(update_strip,'↻  CHECK FOR UPDATES',self.check_for_updates,True)
        self.update_button.configure(padx=22,pady=11,font=('Segoe UI Semibold',10),takefocus=True,highlightthickness=1,highlightbackground='#72E8B2')
        self.update_button.pack(side='left')
        self.label(update_strip,'SOFTWARE',bg=COLORS['panel2'],fg=COLORS['silver'],font=('Segoe UI Semibold',8)).pack(side='left',padx=(16,0))
        self.label(update_strip,f'Installed build {BUILD_LABEL}  •  AUTOMATIC CHECK + VERIFIED INSTALL',bg=COLORS['panel2'],fg=COLORS['text'],font=('Segoe UI',9)).pack(side='left',padx=(9,0))
        self.bind_all('<Control-u>',lambda event:self.check_for_updates())
        app_menu=tk.Menu(self,tearoff=0)
        help_menu=tk.Menu(app_menu,tearoff=0)
        help_menu.add_command(label='Check for updates…',command=self.check_for_updates,accelerator='Ctrl+U')
        help_menu.add_command(label='About FlipStation',command=lambda: messagebox.showinfo('About FlipStation',f'{APP_NAME} {BUILD_LABEL}\nReselling Intelligence\nUpdate channel: {UPDATE_REPOSITORY}'))
        app_menu.add_cascade(label='Help',menu=help_menu)
        self.configure(menu=app_menu)
        page_host=tk.Frame(workspace,bg=COLORS['bg']); page_host.pack(fill='both',expand=True,padx=25,pady=(8,4))
        self.nb=NavigationController(nav_items,page_host)
        self.dashboard=tk.Frame(page_host,bg=COLORS['bg']); self.products_tab=tk.Frame(page_host,bg=COLORS['bg']); self.comps_tab=tk.Frame(page_host,bg=COLORS['bg']); self.market_tab=tk.Frame(page_host,bg=COLORS['bg']); self.scanner_tab=tk.Frame(page_host,bg=COLORS['bg']); self.inventory_tab=tk.Frame(page_host,bg=COLORS['bg']); self.settings_tab=tk.Frame(page_host,bg=COLORS['bg'])
        self.nb.add(self.dashboard,text='  🏆  Overview  '); self.nb.add(self.products_tab,text='  🎒  Products  '); self.nb.add(self.comps_tab,text='  📊  Sold Comparables  '); self.nb.add(self.market_tab,text='  🔎  Market Research  '); self.nb.add(self.scanner_tab,text='  ⚡  Deal Scanner  '); self.nb.add(self.inventory_tab,text='  📦  Inventory  '); self.nb.add(self.settings_tab,text='  ⚙  Settings  ')
        self.page_descriptions={self.dashboard:'Your watchlist, market evidence, and inventory at a glance.',self.products_tab:'Track product assumptions and review evidence-backed opportunity scores.',self.comps_tab:'Inspect completed-sale evidence, match quality, and price ranges.',self.market_tab:'Research active asking prices separately from sold evidence.',self.scanner_tab:'Review RSS discoveries, product matches, and scored leads.',self.inventory_tab:'Track acquisition through sale and realized transaction results.',self.settings_tab:'Configure buying rules, connected data, updates, and maintenance.'}
        self.nb.on_change=self._page_changed
        self.build_dashboard(); self.build_products(); self.build_comps(); self.build_market(); self.build_scanner(); self.build_inventory(); self.build_settings()
        footer=tk.Frame(workspace,bg=COLORS['bg']); footer.pack(fill='x',padx=25,pady=(3,8))
        self.label(footer,f'FLIPSTATION {BUILD_LABEL}  •  LOCAL-FIRST  •  PAYMENT DETAILS NEVER STORED',bg=COLORS['bg'],fg=COLORS['muted'],font=('Segoe UI',8)).pack(side='left')
        self.label(footer,'●  READY FOR YOUR NEXT FLIP',bg=COLORS['bg'],fg=COLORS['success'],font=('Segoe UI Semibold',8)).pack(side='right')
    def card(self,parent,title,value,sub,fg=None):
        palette=[COLORS['blue'],COLORS['green'],COLORS['violet'],COLORS['success']]
        idx=len(getattr(self,'kpi',[])); accent=palette[idx%len(palette)]
        f=tk.Frame(parent,bg=COLORS['panel'],padx=16,pady=13,highlightthickness=1,highlightbackground=COLORS['line'])
        tk.Frame(f,bg=accent,height=3).pack(fill='x',pady=(0,10))
        self.label(f,title.upper(),bg=COLORS['panel'],fg=COLORS['muted'],font=('Segoe UI Semibold',8)).pack(anchor='w')
        self.label(f,value,bg=COLORS['panel'],fg=fg or COLORS['ink'],font=('Segoe UI Semibold',23)).pack(anchor='w',pady=(3,1))
        self.label(f,sub,bg=COLORS['panel'],fg=COLORS['muted'],font=('Segoe UI',8)).pack(anchor='w')
        return f
    def build_dashboard(self):
        intro=tk.Frame(self.dashboard,bg=COLORS['bg']); intro.pack(fill='x',pady=(7,11))
        self.label(intro,'Research pulse',bg=COLORS['bg'],fg=COLORS['ink'],font=('Segoe UI Semibold',15)).pack(side='left')
        self.label(intro,'Stored data only · estimates are not realized results',bg=COLORS['bg'],fg=COLORS['muted'],font=('Segoe UI',9)).pack(side='left',padx=12,pady=(4,0))
        self.btn(intro,'＋ Add product',self.add_product_dialog,True).pack(side='right')
        row=tk.Frame(self.dashboard,bg=COLORS['bg']); row.pack(fill='x'); self.kpi=[]
        for _ in range(4):
            c=self.card(row,'—','—','—'); c.pack(side='left',fill='x',expand=True,padx=(0,10)); self.kpi.append(c)
        mid=tk.Frame(self.dashboard,bg=COLORS['bg']); mid.pack(fill='both',expand=True,pady=(12,10))
        chart=tk.Frame(mid,bg=COLORS['panel'],padx=15,pady=13,highlightthickness=1,highlightbackground=COLORS['line']); chart.pack(side='left',fill='both',expand=True,padx=(0,10))
        head=tk.Frame(chart,bg=COLORS['panel']); head.pack(fill='x')
        self.label(head,'Sold market evidence',bg=COLORS['panel'],font=('Segoe UI Semibold',11)).pack(side='left')
        self.label(head,'Stored completed sales · last 6 months',bg=COLORS['panel'],fg=COLORS['muted'],font=('Segoe UI',8)).pack(side='right')
        self.trend_canvas=tk.Canvas(chart,bg=COLORS['panel'],height=178,bd=0,highlightthickness=0); self.trend_canvas.pack(fill='both',expand=True,pady=(8,0))
        self.trend_canvas.bind('<Configure>',lambda event:self._draw_market_trend())
        pipeline=tk.Frame(mid,bg=COLORS['panel'],width=285,padx=15,pady=13,highlightthickness=1,highlightbackground=COLORS['line']); pipeline.pack(side='right',fill='y'); pipeline.pack_propagate(False)
        self.label(pipeline,'Inventory pipeline',bg=COLORS['panel'],font=('Segoe UI Semibold',11)).pack(anchor='w')
        self.label(pipeline,'Items by current status',bg=COLORS['panel'],fg=COLORS['muted'],font=('Segoe UI',8)).pack(anchor='w',pady=(2,12))
        self.pipeline_rows=tk.Frame(pipeline,bg=COLORS['panel']); self.pipeline_rows.pack(fill='both',expand=True)
        bottom=tk.Frame(self.dashboard,bg=COLORS['panel'],padx=13,pady=11,highlightthickness=1,highlightbackground=COLORS['line']); bottom.pack(fill='both',expand=True)
        title=tk.Frame(bottom,bg=COLORS['panel']); title.pack(fill='x',pady=(0,6))
        self.label(title,'Best reviewed opportunities',bg=COLORS['panel'],font=('Segoe UI Semibold',11)).pack(side='left')
        self.label(title,'Requires qualifying sold comps and saved acquisition assumptions',bg=COLORS['panel'],fg=COLORS['muted'],font=('Segoe UI',8)).pack(side='right')
        self.eligible=ttk.Treeview(bottom,columns=('product','profit','roi','comps','score','status'),show='headings',height=4)
        for col,w in [('product',250),('profit',95),('roi',80),('comps',75),('score',85),('status',165)]: self.eligible.heading(col,text={'comps':'Sold comps'}.get(col,col.title())); self.eligible.column(col,width=w,anchor='w' if col in ('product','status') else 'center')
        self.eligible.tag_configure('eligible',foreground=COLORS['success']); self.eligible.pack(fill='both',expand=True)
    def build_products(self):
        top=tk.Frame(self.products_tab,bg=COLORS['bg']); top.pack(fill='x',padx=16,pady=16); self.label(top,'Product watchlist',bg=COLORS['bg'],font=('Segoe UI Semibold',16)).pack(side='left')
        self.product_search=self.entry(top,'Search name, SKU, category, or retailer',33); self.product_search.pack(side='left',padx=(18,8)); self.product_search.bind('<KeyRelease>',lambda event:self.refresh_products())
        self.product_score_filter=ttk.Combobox(top,state='readonly',values=('All opportunities','Strong opportunity','Potential opportunity','Weak opportunity','Insufficient evidence'),width=20); self.product_score_filter.set('All opportunities'); self.product_score_filter.pack(side='left'); self.product_score_filter.bind('<<ComboboxSelected>>',lambda event:self.refresh_products())
        self.btn(top,'＋ Add product',self.add_product_dialog,True).pack(side='right'); self.btn(top,'Delete selected',self.delete_selected).pack(side='right',padx=8)
        body=tk.Frame(self.products_tab,bg=COLORS['bg']); body.pack(fill='both',expand=True,padx=16,pady=(0,14)); cols=('name','retailer','buy','conservative','profit','roi','comps','decision','score','opportunity'); self.prod_tree=ttk.Treeview(body,columns=cols,show='headings'); widths=[210,110,85,105,90,70,65,130,70,175]
        for c,w in zip(cols,widths): self.prod_tree.heading(c,text={'score':'Deal score','opportunity':'Opportunity'}.get(c,c.title())); self.prod_tree.column(c,width=w,anchor='w' if c in ('name','retailer','decision','opportunity') else 'center')
        self.prod_tree.tag_configure('eligible',foreground='#79C7AC'); self.prod_tree.tag_configure('blocked',foreground='#E18A98'); self.prod_tree.tag_configure('strong',foreground=COLORS['success']); self.prod_tree.bind('<<TreeviewSelect>>',self.on_product_select); self.prod_tree.bind('<Double-1>',lambda e:self.edit_selected())
        horizontal=ttk.Scrollbar(body,orient='horizontal',command=self.prod_tree.xview); self.prod_tree.configure(xscrollcommand=horizontal.set); horizontal.pack(fill='x',side='bottom'); self.prod_tree.pack(fill='both',expand=True)
        bar=tk.Frame(self.products_tab,bg=COLORS['bg']); bar.pack(fill='x',padx=16,pady=(0,16)); self.btn(bar,'Edit selected',self.edit_selected).pack(side='left'); self.btn(bar,'View comps',lambda:self.nb.select(self.comps_tab)).pack(side='left',padx=8); self.btn(bar,'Open product URL',self.open_product_url).pack(side='left'); self.btn(bar,'Why this score?',self.show_selected_score).pack(side='left',padx=8)

    def build_inventory(self):
        top=tk.Frame(self.inventory_tab,bg=COLORS['bg']); top.pack(fill='x',padx=16,pady=(16,10))
        self.label(top,'Inventory',bg=COLORS['bg'],font=('Segoe UI Semibold',17)).pack(side='left')
        self.btn(top,'＋ Add item',self.inventory_add,True).pack(side='right')
        bar=tk.Frame(self.inventory_tab,bg=COLORS['bg']); bar.pack(fill='x',padx=16,pady=(0,10))
        self.inventory_search=self.entry(bar,'Search name, category, source, or marketplace',42); self.inventory_search.pack(side='left')
        self.inventory_search.bind('<KeyRelease>',lambda event:self.refresh_inventory())
        self.inventory_status=ttk.Combobox(bar,state='readonly',values=('All statuses',*STATUSES),width=19)
        self.inventory_status.set('All statuses'); self.inventory_status.pack(side='left',padx=10)
        self.inventory_status.bind('<<ComboboxSelected>>',lambda event:self.refresh_inventory())
        self.label(bar,'Realized profit appears only for records marked Sold.',bg=COLORS['bg'],fg=COLORS['muted']).pack(side='right')
        body=tk.Frame(self.inventory_tab,bg=COLORS['bg']); body.pack(fill='both',expand=True,padx=16,pady=(0,10))
        columns=('status','name','acquired','cost','listing','sale','realized','roi')
        self.inventory_tree=ttk.Treeview(body,columns=columns,show='headings')
        headings={'status':'Status','name':'Item','acquired':'Acquired','cost':'Acquisition cost','listing':'Listing price','sale':'Sale price','realized':'Realized net','roi':'Realized ROI'}
        widths={'status':120,'name':240,'acquired':105,'cost':125,'listing':115,'sale':105,'realized':125,'roi':105}
        for key in columns:
            self.inventory_tree.heading(key,text=headings[key],command=lambda col=key:self.sort_inventory(col))
            self.inventory_tree.column(key,width=widths[key],anchor='w' if key in ('status','name') else 'center')
        self.inventory_tree.tag_configure('sold',foreground=COLORS['success'])
        self.inventory_tree.tag_configure('loss',foreground=COLORS['red'])
        horizontal=ttk.Scrollbar(body,orient='horizontal',command=self.inventory_tree.xview); self.inventory_tree.configure(xscrollcommand=horizontal.set); horizontal.pack(fill='x',side='bottom'); self.inventory_tree.pack(fill='both',expand=True)
        self.inventory_tree.bind('<Double-1>',lambda event:self.inventory_edit())
        actions=tk.Frame(self.inventory_tab,bg=COLORS['bg']); actions.pack(fill='x',padx=16,pady=(0,14))
        self.btn(actions,'Edit selected',self.inventory_edit).pack(side='left')
        self.btn(actions,'Delete selected',self.inventory_delete).pack(side='left',padx=8)
        self._inventory_sort='updated'; self._inventory_desc=True

    def sort_inventory(self, column):
        key={'name':'name','status':'status','acquired':'acquired','cost':'cost','listing':'listing','sale':'sale','realized':'realized','roi':'roi'}.get(column,'updated')
        if self._inventory_sort == key:
            self._inventory_desc=not self._inventory_desc
        else:
            self._inventory_sort=key; self._inventory_desc=False
        self.refresh_inventory()

    def refresh_inventory(self):
        if not hasattr(self,'inventory_tree'): return
        for row in self.inventory_tree.get_children(): self.inventory_tree.delete(row)
        for item in self.store.inventory.list_items(self.inventory_search.get(),self.inventory_status.get(),self._inventory_sort,self._inventory_desc):
            is_sold=item['status']=='Sold'
            profit=f"${item['realized_profit']:.2f}" if is_sold else '—'
            roi=f"{item['roi']:.1f}%" if is_sold and item['roi'] is not None else '—'
            tags=('sold',) if is_sold and item['realized_profit'] >= 0 else (('loss',) if is_sold else ())
            self.inventory_tree.insert('', 'end',iid=str(item['id']),values=(item['status'],item['name'],item['acquisition_date'],f"${item['acquisition_cost']:.2f}",f"${item['listing_price']:.2f}" if item['listing_price'] else '—',f"${item['sale_price']:.2f}" if is_sold else '—',profit,roi),tags=tags)

    def _inventory_values_dialog(self, item=None):
        win=tk.Toplevel(self); win.title('Edit inventory item' if item else 'Add inventory item'); win.configure(bg=COLORS['bg']); win.geometry('790x620'); win.minsize(700,560); win.transient(self); win.grab_set()
        form=tk.Frame(win,bg=COLORS['bg'],padx=20,pady=16); form.pack(fill='both',expand=True)
        self.label(form,'Inventory details',bg=COLORS['bg'],font=('Segoe UI Semibold',16)).grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,12))
        fields=[('Product name','name',''),('Category','category',''),('Acquisition date (YYYY-MM-DD)','acquisition_date',date.today().isoformat()),('Purchase source','purchase_source',''),('Purchase price ($)','purchase_price','0'),('Acquisition shipping ($)','acquisition_shipping','0'),('Other acquisition costs ($)','other_acquisition_cost','0'),('Listing price ($)','listing_price','0'),('Marketplace','marketplace',''),('Status','status','Purchased'),('Sale price ($)','sale_price','0'),('Selling fees ($)','selling_fees','0'),('Shipping expense ($)','shipping_expense','0'),('Other transaction costs ($)','other_transaction_cost','0'),('Sale date (YYYY-MM-DD)','sale_date',''),('Product image path','image_path','')]
        widgets={}
        for i,(label,key,default) in enumerate(fields):
            if key=='image_path': row=1+i//2; group=0
            else: row=1+i//2; group=(i%2)*2
            self.label(form,label,bg=COLORS['bg']).grid(row=row,column=group,sticky='w',padx=(0,8),pady=5)
            value=item[key] if item else default
            if key=='status':
                widget=ttk.Combobox(form,state='readonly',values=STATUSES,width=24); widget.set(value)
            else:
                widget=self.entry(form,value,28)
            widget.grid(row=row,column=group+1,sticky='ew',pady=5)
            widgets[key]=widget
            if key=='image_path':
                self.btn(form,'Browse…',lambda w=widget:self._browse_inventory_image(w)).grid(row=row,column=2,sticky='e',padx=(5,0))
        form.columnconfigure(1,weight=1); form.columnconfigure(3,weight=1)
        note=self.label(form,'Realized net = sale price − selling fees − shipping expense − transaction costs − purchase and acquisition costs. ROI uses the full acquisition cost.',bg=COLORS['bg'],fg=COLORS['muted'],wraplength=720,justify='left')
        note.grid(row=9,column=0,columnspan=4,sticky='w',pady=(12,5))
        def save():
            values={key:widget.get().strip() for key,widget in widgets.items()}
            try:
                self.store.inventory.update(item['id'],values) if item else self.store.inventory.create(values)
            except Exception as exc:
                messagebox.showerror('Check inventory details',str(exc),parent=win); return
            win.destroy(); self.refresh_inventory()
        self.btn(form,'Save inventory item',save,True).grid(row=10,column=3,sticky='e',pady=(10,0))

    def _browse_inventory_image(self, widget):
        path=filedialog.askopenfilename(parent=self,title='Choose product image',filetypes=[('Images','*.png *.gif *.jpg *.jpeg *.bmp'),('All files','*.*')])
        if path:
            widget.delete(0,'end'); widget.insert(0,path)

    def inventory_add(self): self._inventory_values_dialog()

    def inventory_edit(self):
        selection=self.inventory_tree.selection()
        if not selection:
            messagebox.showinfo('Select an item','Choose an inventory item first.'); return
        item=self.store.inventory.get(int(selection[0]))
        if item: self._inventory_values_dialog(dict(item))

    def inventory_delete(self):
        selection=self.inventory_tree.selection()
        if not selection:
            messagebox.showinfo('Select an item','Choose an inventory item first.'); return
        if messagebox.askyesno('Delete inventory item','Delete this inventory record? This cannot be undone.'):
            self.store.inventory.delete(int(selection[0])); self.refresh_inventory()
    def build_comps(self):
        top=tk.Frame(self.comps_tab,bg=COLORS['bg']); top.pack(fill='x',padx=16,pady=16); self.label(top,'Sold comparable sales',bg=COLORS['bg'],font=('Segoe UI Semibold',16)).pack(side='left'); self.comp_product=ttk.Combobox(top,state='readonly',width=34); self.comp_product.pack(side='left',padx=18); self.comp_product.bind('<<ComboboxSelected>>',lambda e:self.refresh_comps()); self.btn(top,'＋ Add sold comp',self.add_comp_dialog,True).pack(side='right'); self.btn(top,'Import CSV',self.import_comps).pack(side='right',padx=8); self.btn(top,'Delete comp',self.delete_comp).pack(side='right',padx=8)
        note=tk.Frame(self.comps_tab,bg=COLORS['panel'],padx=12,pady=10); note.pack(fill='x',padx=16,pady=(0,10)); self.comp_summary=self.label(note,'Select a product to inspect its dated sales evidence.',bg=COLORS['panel'],fg=COLORS['muted']); self.comp_summary.pack(anchor='w')
        comp_body=tk.Frame(self.comps_tab,bg=COLORS['bg']); comp_body.pack(fill='both',expand=True,padx=16,pady=(0,16))
        cols=('date','marketplace','sold','shipping','condition','match','qualification','source_type','checked','source'); self.comp_tree=ttk.Treeview(comp_body,columns=cols,show='headings'); widths=[105,100,82,82,120,70,140,85,130,250]
        for c,w in zip(cols,widths): self.comp_tree.heading(c,text={'qualification':'Use in estimate','source_type':'Entry','checked':'Added / checked','source':'Source link'}.get(c,c.title())); self.comp_tree.column(c,width=w,anchor='w' if c in ('marketplace','condition','source','qualification','source_type','checked') else 'center')
        self.comp_tree.tag_configure('included',foreground=COLORS['success']); self.comp_tree.tag_configure('excluded',foreground=COLORS['red'])
        comp_x=ttk.Scrollbar(comp_body,orient='horizontal',command=self.comp_tree.xview); self.comp_tree.configure(xscrollcommand=comp_x.set)
        self.comp_tree.pack(fill='both',expand=True); comp_x.pack(fill='x',side='bottom')
    def build_market(self):
        top=tk.Frame(self.market_tab,bg=COLORS['bg']); top.pack(fill='x',padx=16,pady=16)
        self.label(top,'Marketplace research',bg=COLORS['bg'],font=('Segoe UI Semibold',16)).pack(side='left')
        self.market_query=self.entry(top,'Product name / SKU',38); self.market_query.pack(side='left',padx=14)
        self.btn(top,'Search live eBay listings',self.search_ebay,True).pack(side='left')
        self.btn(top,'Open eBay sold search',self.open_sold_research).pack(side='left',padx=8)
        self.btn(top,'Other market references',self.open_other_market_references).pack(side='left',padx=8)
        info=tk.Frame(self.market_tab,bg=COLORS['panel'],padx=13,pady=10); info.pack(fill='x',padx=16,pady=(0,10))
        self.label(info,'Live eBay results below are ACTIVE asking-price listings, not completed sales. Sold comps open in eBay search and must be verified/imported separately. eBay API credentials are stored encrypted with Windows DPAPI.',bg=COLORS['panel'],fg=COLORS['muted'],wraplength=1050,justify='left').pack(anchor='w')
        cols=('title','price','shipping','total','condition','url')
        self.market_tree=ttk.Treeview(self.market_tab,columns=cols,show='headings')
        for c,w in [('title',420),('price',95),('shipping',95),('total',95),('condition',130),('url',330)]: self.market_tree.heading(c,text=c.title()); self.market_tree.column(c,width=w,anchor='w' if c in ('title','condition','url') else 'center')
        self.market_tree.pack(fill='both',expand=True,padx=16,pady=(0,8)); self.market_tree.bind('<Double-1>',self.open_market_listing)
        bar=tk.Frame(self.market_tab,bg=COLORS['bg']); bar.pack(fill='x',padx=16,pady=(0,14))
        self.btn(bar,'Open selected listing',self.open_market_listing).pack(side='left')
        self.btn(bar,'Use selected as buy cost',self.apply_market_listing).pack(side='left',padx=8)
        self.market_status=self.label(bar,'No marketplace search run yet.',bg=COLORS['bg'],fg=COLORS['muted']); self.market_status.pack(side='right')

    def search_ebay(self):
        query=self.market_query.get().strip()
        if not query:
            self.on_product_select(); p=self.store.product(self.selected_id) if self.selected_id else None
            query=(p['name']+' '+(p['sku'] or '')).strip() if p else ''
            if query: self.market_query.delete(0,'end'); self.market_query.insert(0,query)
        if not query:
            messagebox.showinfo('Enter a product','Enter a product name or SKU to search.'); return
        cred_path=os.path.join(APP_DIR,'ebay_credentials.dpapi')
        if not os.path.exists(cred_path):
            messagebox.showinfo('eBay API setup','Add your eBay Developer App ID and Cert ID in Settings, then save credentials.'); self.nb.select(self.settings_tab); return
        self.market_status.config(text='Searching eBay active listings…')
        def worker():
            try:
                client_id,secret=load_credentials(cred_path)
                token=get_app_token(client_id,secret)
                rows=search_active_listings(token,query,30)
                def finish():
                    if self._closing:return
                    for item in self.market_tree.get_children(): self.market_tree.delete(item)
                    self.market_rows={}
                    for i,row in enumerate(rows):
                        iid=str(i); self.market_rows[iid]=row
                        self.market_tree.insert('','end',iid=iid,values=(row['title'],f"{row['price']:.2f} {row['currency']}",(f"{row['shipping']:.2f} {row['currency']}" if row['shipping'] is not None else 'Unknown'),(f"{row['total_price']:.2f} {row['currency']}" if row.get('total_price') is not None else 'Unknown'),row['condition'],row['url']))
                    self.market_status.config(text=f'{len(rows)} active listings • {datetime.now().strftime("%H:%M:%S")}')
                if not self._closing:
                    try: self.after(0,finish)
                    except tk.TclError: pass
            except Exception as ex:
                msg=str(ex)
                if not self._closing:
                    try:
                        self.after(0,lambda: self.market_status.config(text='Search failed — see error dialog'))
                        self.after(0,lambda msg=msg: messagebox.showerror('eBay search failed',msg))
                    except tk.TclError: pass
        threading.Thread(target=worker,daemon=True).start()

    def open_market_listing(self,event=None):
        sel=self.market_tree.selection()
        if sel:
            row=getattr(self,'market_rows',{}).get(sel[0])
            if row and row.get('url'): self.open_external_url(row['url'])

    def apply_market_listing(self):
        sel=self.market_tree.selection()
        if not sel: messagebox.showinfo('Select listing','Select an eBay listing first.'); return
        row=getattr(self,'market_rows',{}).get(sel[0]); self.on_product_select()
        if not row: return
        p=self.store.product(self.selected_id) if self.selected_id else None
        if not p: messagebox.showinfo('Select product','Select a product in Products & AutoBuy first.'); return
        if row['shipping'] is None:
            messagebox.showwarning('Shipping not available','eBay did not return a shipping amount for this listing. Open the listing and verify the checkout total before updating the buy cost.'); return
        if row.get('currency') != 'USD':
            messagebox.showwarning('Currency needs review',f"This listing is priced in {row.get('currency')}, not USD. Convert and verify the landed cost before applying it."); return
        landed=row['total_price']
        vals=[p[k] for k in ['name','sku','category','retailer','url']]
        vals[3]='eBay'; vals[4]=row['url']
        vals += [landed,p['quantity'],p['fee_pct'],p['fee_fixed'],p['outbound_shipping'],p['min_profit'],p['min_roi'],p['min_comps'],p['max_comp_age']]
        self.store.update_product(p['id'],vals); self.refresh_all()
        messagebox.showinfo('Buy cost updated',f"Saved ${landed:.2f} (item + displayed shipping) as the product's buy cost. Verify taxes, condition and listing details before purchasing.")

    def open_sold_research(self):
        q=self.market_query.get().strip()
        if not q:
            self.on_product_select(); p=self.store.product(self.selected_id) if self.selected_id else None
            q=(p['name']+' '+(p['sku'] or '')).strip() if p else ''
        if not q: messagebox.showinfo('Enter a product','Enter a product name or select a product first.'); return
        encoded=quote_plus(q)
        webbrowser.open('https://www.ebay.com/sch/i.html?_nkw='+encoded+'&LH_Sold=1&LH_Complete=1')

    def open_other_market_references(self):
        q=self.market_query.get().strip()
        if not q:
            self.on_product_select(); p=self.store.product(self.selected_id) if self.selected_id else None
            q=(p['name']+' '+(p['sku'] or '')).strip() if p else ''
        if not q: messagebox.showinfo('Enter a product','Enter a product or select one first.'); return
        encoded=quote_plus(q)
        # These are research pages, not verified completed-sale feeds.
        webbrowser.open('https://stockx.com/search?s='+encoded)
        webbrowser.open('https://www.mercari.com/search/?keyword='+encoded)
        webbrowser.open('https://www.tcgplayer.com/search/all/product?q='+encoded)

    def build_scanner(self):
        top=tk.Frame(self.scanner_tab,bg=COLORS['bg']); top.pack(fill='x',padx=16,pady=16)
        self.label(top,'Deal feed monitor',bg=COLORS['bg'],font=('Segoe UI Semibold',16)).pack(side='left')
        self.btn(top,'＋ Add RSS / Atom feed',self.add_feed_dialog,True).pack(side='right')
        self.btn(top,'Remove selected feed',self.remove_feed).pack(side='right',padx=8)
        self.btn(top,'Scan feeds now',self.scan_feeds).pack(side='right',padx=8)
        confidence=tk.Frame(self.scanner_tab,bg=COLORS['panel'],padx=12,pady=9,highlightthickness=1,highlightbackground=COLORS['line']); confidence.pack(fill='x',padx=16,pady=(0,9))
        self.label(confidence,'Automatic product match confidence',bg=COLORS['panel'],font=('Segoe UI Semibold',9)).pack(side='left')
        self.feed_threshold=ttk.Combobox(confidence,state='readonly',values=('0.70','0.75','0.80','0.82','0.85','0.90','0.95'),width=7)
        self.feed_threshold.set(self.store.setting('feed_match_threshold')); self.feed_threshold.pack(side='left',padx=9)
        self.btn(confidence,'Save threshold',self.save_feed_threshold).pack(side='left')
        self.btn(confidence,'Match / correct selected',self.match_feed_item_dialog,True).pack(side='right')
        self.btn(confidence,'Matching evidence',self.show_feed_match_evidence).pack(side='right',padx=8)
        self.btn(confidence,'Open source link',self.open_feed_item).pack(side='right',padx=8)
        note=tk.Frame(self.scanner_tab,bg=COLORS['panel'],padx=12,pady=10); note.pack(fill='x',padx=16,pady=(0,10))
        self.label(note,'Low-resource feed monitoring: only scans sources you add. RSS/Atom entries are discovery leads, not sold evidence or scored opportunities until linked to a product, acquisition cost, and qualifying completed sales. Verify price, availability, exact match, and retailer terms before buying.',bg=COLORS['panel'],fg=COLORS['muted'],wraplength=1000,justify='left').pack(anchor='w')
        self.label(self.scanner_tab,'Configured sources',bg=COLORS['bg'],font=('Segoe UI Semibold',11)).pack(anchor='w',padx=16,pady=(2,5))
        self.feed_tree=ttk.Treeview(self.scanner_tab,columns=('name','url','added'),show='headings',height=4)
        for c,w in [('name',180),('url',650),('added',150)]: self.feed_tree.heading(c,text=c.title()); self.feed_tree.column(c,width=w,anchor='w')
        self.feed_tree.pack(fill='x',padx=16)
        self.label(self.scanner_tab,'Recent feed discoveries',bg=COLORS['bg'],font=('Segoe UI Semibold',11)).pack(anchor='w',padx=16,pady=(14,5))
        self.feed_item_tree=ttk.Treeview(self.scanner_tab,columns=('date','source','title','price','match','confidence','score'),show='headings')
        for c,w in [('date',105),('source',125),('title',320),('price',85),('match',180),('confidence',85),('score',145)]: self.feed_item_tree.heading(c,text={'match':'Product match','confidence':'Confidence','score':'Deal score'}.get(c,c.title())); self.feed_item_tree.column(c,width=w,anchor='w' if c in ('source','title','match','score') else 'center')
        self.feed_item_tree.pack(fill='both',expand=True,padx=16,pady=(0,16))
        self.feed_item_tree.bind('<Double-1>',self.show_feed_match_evidence)
        self.scanner_status=self.label(self.scanner_tab,'No feed scan has run yet.',bg=COLORS['bg'],fg=COLORS['muted']); self.scanner_status.pack(anchor='w',padx=16,pady=(0,10))
    def add_feed_dialog(self):
        win=tk.Toplevel(self); win.title('Add deal feed'); win.configure(bg=COLORS['bg']); win.geometry('520x220'); win.transient(self); win.grab_set()
        form=tk.Frame(win,bg=COLORS['bg'],padx=20,pady=18); form.pack(fill='both',expand=True)
        self.label(form,'Feed name',bg=COLORS['bg']).grid(row=0,column=0,sticky='w',pady=8); name=self.entry(form,'Retailer / deal source',38); name.grid(row=0,column=1,pady=8)
        self.label(form,'RSS / Atom URL',bg=COLORS['bg']).grid(row=1,column=0,sticky='w',pady=8); url=self.entry(form,'https://',38); url.grid(row=1,column=1,pady=8)
        def save():
            from urllib.parse import urlparse
            u=url.get().strip(); n=name.get().strip(); parsed=urlparse(u)
            if not n or parsed.scheme not in ('http','https') or not parsed.netloc:
                messagebox.showerror('Invalid feed','Enter a name and a valid http(s) RSS/Atom URL.',parent=win); return
            try: self.store.add_feed(n,u); win.destroy(); self.refresh_scanner()
            except sqlite3.IntegrityError: messagebox.showerror('Feed already added','That feed URL is already configured.',parent=win)
        self.btn(form,'Save feed',save,True).grid(row=2,column=1,sticky='e',pady=12)
    def remove_feed(self):
        sel=self.feed_tree.selection()
        if not sel: return
        fid=int(sel[0])
        if messagebox.askyesno('Remove feed','Remove this feed and its stored discoveries?'): self.store.delete_feed(fid); self.refresh_scanner()
    def auto_scan_tick(self):
        if self.store.feeds(): self.scan_feeds(silent=True)
        self.after(30*60*1000,self.auto_scan_tick)
    def scan_feeds(self,silent=False):
        if self._scan_running: return
        feeds=self.store.feeds()
        if not feeds: messagebox.showinfo('No feeds','Add an RSS or Atom feed first.'); return
        self._scan_running=True
        self.scanner_status.config(text='Scanning feeds…')
        def worker():
            discoveries=[]; errors=[]
            for f in feeds:
                try:
                    req=urllib.request.Request(f['url'],headers={'User-Agent':f'FlipStation/{VERSION} feed-reader'})
                    with urllib.request.urlopen(req,timeout=12) as response: raw=response.read(2_000_000)
                    root=ET.fromstring(raw)
                    entries=root.findall('.//item') or root.findall('.//{http://www.w3.org/2005/Atom}entry')
                    for item in entries[:100]:
                        def find_text(names):
                            for node in item.iter():
                                tag=node.tag.rsplit('}',1)[-1].lower()
                                if tag in names and node.text: return node.text.strip()
                            return ''
                        title=html.unescape(find_text({'title'})) or '(untitled feed item)'
                        link=find_text({'link'})
                        if not link:
                            for node in item.iter():
                                if node.tag.rsplit('}',1)[-1].lower()=='link' and node.attrib.get('href'): link=node.attrib['href']; break
                        published=find_text({'pubdate','published','updated','date'})
                        try:
                            dt=parsedate_to_datetime(published) if ',' in published else datetime.fromisoformat(published.replace('Z','+00:00'))
                            published=dt.date().isoformat()
                        except Exception: published=published[:10] if len(published)>=10 else ''
                        summary=html.unescape(find_text({'description','summary','content'}))[:1200]
                        match=re.search(r'(?<!\w)\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)',title+' '+summary)
                        price=float(match.group(1).replace(',','')) if match else None
                        discoveries.append((f['id'],f['name'],title,link,published,summary,price))
                except Exception as ex: errors.append(f"{f['name']}: {ex}")
            def finish():
                if self._closing: return
                self._scan_running=False
                new=[]
                for fid,fname,title,link,published,summary,price in discoveries:
                    if self.store.add_feed_item(fid,title,link,published,summary,price): new.append((fname,title,price))
                self.refresh_scanner(); self.scanner_status.config(text=f"Scan finished: {len(new)} new item(s), {len(errors)} source error(s). {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                if new:
                    self.bell()
                    if not silent: messagebox.showinfo('New deal discoveries',f"Found {len(new)} new feed item(s). Review them in Recent feed discoveries.")
                if errors and not silent: messagebox.showwarning('Some feeds failed','\n'.join(errors[:8]))
            self.after(0,finish)
        threading.Thread(target=worker,daemon=True).start()
    def refresh_scanner(self):
        if not hasattr(self,'feed_tree'): return
        for tree in (self.feed_tree,self.feed_item_tree):
            for x in tree.get_children(): tree.delete(x)
        for f in self.store.feeds(): self.feed_tree.insert('','end',iid=str(f['id']),values=(f['name'],f['url'],f['added_at'][:10]))
        products=[dict(product) for product in self.store.products()]
        threshold=float(self.store.setting('feed_match_threshold'))
        for item in self.store.feed_items():
            if item['match_method']!='manual':
                result=match_product(item['title'],item['summary'] or '',products,threshold)
                match=result['match']; candidate=result['best_candidate']
                pid=match['product_id'] if match else None
                confidence=(match or candidate)['confidence'] if (match or candidate) else None
                method='automatic' if match else ('uncertain' if candidate else 'unmatched')
                if item['matched_product_id']!=pid or item['match_method']!=method or item['match_confidence']!=confidence:
                    self.store.update_feed_match(item['id'],pid,confidence,method)
            refreshed=self.store.db.execute('''SELECT i.*,p.name AS matched_product_name FROM feed_items i LEFT JOIN products p ON p.id=i.matched_product_id WHERE i.id=?''',(item['id'],)).fetchone()
            score=self._score_feed_item(refreshed)
            match_name=refreshed['matched_product_name'] or ('Uncertain match' if refreshed['match_method']=='uncertain' else 'Unmatched')
            conf=f"{refreshed['match_confidence']*100:.0f}%" if refreshed['match_confidence'] is not None else '—'
            shown_score=f"{score['classification']} · {score['score']}/100" if score and score['score'] is not None else (score['classification'] if score else 'No verified price')
            self.feed_item_tree.insert('','end',iid=str(item['id']),values=(item['published_at'] or 'Date unavailable',item['feed_name'],item['title'],f"${item['detected_price']:.2f}" if item['detected_price'] is not None else '—',match_name,conf,shown_score),tags=('matched' if refreshed['matched_product_id'] else 'uncertain' if refreshed['match_method']=='uncertain' else 'unmatched',))
        self.feed_item_tree.tag_configure('matched',foreground=COLORS['success']); self.feed_item_tree.tag_configure('uncertain',foreground='#E8BC67'); self.feed_item_tree.tag_configure('unmatched',foreground=COLORS['muted'])

    def _selected_feed_item(self):
        selection=self.feed_item_tree.selection() if hasattr(self,'feed_item_tree') else ()
        return self.store.db.execute('SELECT * FROM feed_items WHERE id=?',(int(selection[0]),)).fetchone() if selection else None

    def _score_feed_item(self,item):
        if not item or not item['matched_product_id'] or not item['detected_price'] or item['detected_price']<=0: return None
        product=self.store.product(item['matched_product_id'])
        if not product: return None
        return score_deal(float(item['detected_price']),[dict(comp) for comp in self.store.comps(product['id'])],fee_pct=product['fee_pct'],fee_fixed=product['fee_fixed'],shipping_cost=product['outbound_shipping'],condition=product['condition'],min_comps=product['min_comps'],max_comp_age=product['max_comp_age'])

    def save_feed_threshold(self):
        try: value=float(self.feed_threshold.get())
        except ValueError: messagebox.showerror('Invalid confidence','Choose a confidence threshold from the list.'); return
        self.store.set_setting('feed_match_threshold',f'{value:.2f}'); self.refresh_scanner()

    def match_feed_item_dialog(self,event=None):
        item=self._selected_feed_item()
        if not item: messagebox.showinfo('Select a lead','Choose a feed discovery first.'); return
        win=tk.Toplevel(self); win.title('Match feed lead to product'); win.configure(bg=COLORS['bg']); win.geometry('680x440'); win.transient(self); win.grab_set()
        wrap=tk.Frame(win,bg=COLORS['bg'],padx=22,pady=18); wrap.pack(fill='both',expand=True)
        self.label(wrap,'Review the product identity',bg=COLORS['bg'],font=('Segoe UI Semibold',15)).pack(anchor='w')
        self.label(wrap,item['title'],bg=COLORS['panel'],wraplength=620,justify='left').pack(fill='x',pady=(12,5),ipady=8,ipadx=10)
        products=[dict(product) for product in self.store.products()]
        result=match_product(item['title'],item['summary'] or '',products,float(self.store.setting('feed_match_threshold')))
        options=['— Clear product match —']+[f"{product['id']} | {product['name']}" for product in products]
        choice=ttk.Combobox(wrap,state='readonly',values=options,width=72); choice.pack(anchor='w',pady=8)
        current=f"{item['matched_product_id']} | {item['matched_product_name']}" if item['matched_product_id'] else options[0]
        choice.set(current if current in options else options[0])
        details=tk.Text(wrap,height=8,bg=COLORS['panel'],fg=COLORS['text'],relief='flat',wrap='word',font=('Segoe UI',9),padx=10,pady=8)
        details.pack(fill='both',expand=True,pady=6)
        lines=['Matching evidence:']
        for candidate in result['candidates']:
            lines.append(f"• {candidate['product_name']} — {candidate['confidence']*100:.0f}%: "+'; '.join(candidate['evidence']))
        if not result['candidates']: lines.append('• No saved product has enough name or identifier overlap to suggest a match.')
        details.insert('1.0','\n'.join(lines)); details.configure(state='disabled')
        def save():
            selected=choice.get()
            if selected==options[0]: self.store.update_feed_match(item['id'],None,None,'manual')
            else:
                product_id=int(selected.split('|',1)[0].strip())
                candidate=next((row for row in result['candidates'] if row['product_id']==product_id),None)
                confidence=candidate['confidence'] if candidate else None
                self.store.update_feed_match(item['id'],product_id,confidence,'manual')
            win.destroy(); self.refresh_scanner()
        self.btn(wrap,'Save reviewed match',save,True).pack(anchor='e',pady=(6,0))

    def show_feed_match_evidence(self,event=None):
        item=self._selected_feed_item()
        if not item: return
        product=self.store.product(item['matched_product_id']) if item['matched_product_id'] else None
        lines=[f"Lead: {item['title']}",f"Feed: {item['feed_id']}",f"Match: {product['name'] if product else 'No product match'}",f"Method: {item['match_method']}",f"Confidence: {item['match_confidence']*100:.0f}%" if item['match_confidence'] is not None else 'Confidence: unavailable']
        if product:
            lines.append(f"Evidence: saved product cost ${product['buy_price']:.2f}; lead price {('$%.2f' % item['detected_price']) if item['detected_price'] else 'not detected'} is an unverified asking amount, not a confirmed checkout cost.")
            score=self._score_feed_item(item)
            if score:
                lines.append(f"Provisional score using feed asking price as candidate acquisition cost: {score['classification']}"+(f" ({score['score']}/100)" if score['score'] is not None else ''))
                lines.extend(f"• {reason}" for reason in score['reasons'])
            else: lines.append('No provisional score: a positive price was not detected in this feed item.')
        messagebox.showinfo('Feed match evidence','\n\n'.join(lines))
    def open_feed_item(self,event=None):
        sel=self.feed_item_tree.selection()
        if not sel:return
        item=self.store.db.execute('SELECT url FROM feed_items WHERE id=?',(int(sel[0]),)).fetchone()
        if item and item['url']: self.open_external_url(item['url'])
    def build_settings(self):
        self.label(self.settings_tab,'Buying rules & safety',bg=COLORS['bg'],font=('Segoe UI Semibold',16)).pack(anchor='w',padx=18,pady=(18,4)); self.label(self.settings_tab,'Global defaults used when a product does not override its own rules.',bg=COLORS['bg'],fg=COLORS['muted']).pack(anchor='w',padx=18,pady=(0,15)); form=tk.Frame(self.settings_tab,bg=COLORS['panel'],padx=18,pady=18); form.pack(anchor='nw',padx=18)
        self.settings_entries={}; fields=[('Minimum net profit ($)','min_profit'),('Minimum ROI (%)','min_roi'),('Minimum exact-match comps','min_comps'),('Maximum comp age (days)','max_comp_age')]
        for i,(lab,key) in enumerate(fields): self.label(form,lab,bg=COLORS['panel']).grid(row=i,column=0,sticky='w',pady=8,padx=(0,30)); e=self.entry(form,self.store.setting(key),14); e.grid(row=i,column=1,sticky='w',pady=8); self.settings_entries[key]=e
        self.label(form,'AutoBuy mode',bg=COLORS['panel']).grid(row=4,column=0,sticky='w',pady=8); self.mode=ttk.Combobox(form,values=['Review only — checkout not connected'],state='readonly',width=34); self.mode.set('Review only — checkout not connected'); self.mode.grid(row=4,column=1,sticky='w',pady=8)
        self.btn(form,'Save buying rules',self.save_settings,True).grid(row=5,column=1,sticky='w',pady=(14,2))
        cache=tk.Frame(self.settings_tab,bg=COLORS['panel'],padx=18,pady=15); cache.pack(anchor='nw',padx=18,pady=(0,12),fill='x')
        self.label(cache,'Cache Clear',bg=COLORS['panel'],font=('Segoe UI Semibold',11)).pack(anchor='w')
        self.label(cache,'Finds and clears regenerable Python/temp cache files and verified byte-identical duplicate copies in the application folder. Automatically keeps one verified copy; no per-file selection is needed.',bg=COLORS['panel'],fg=COLORS['muted'],wraplength=790,justify='left').pack(anchor='w',pady=(6,8))
        self.btn(cache,'Clear cache',self.clear_cache_action,True).pack(anchor='w')
        self.label(cache,'Protected: product and sold-comp databases, feed history, encrypted eBay credentials, settings, hidden configuration, backups, old-version folders, required application files and scripts.',bg=COLORS['panel'],fg=COLORS['muted'],wraplength=790,justify='left').pack(anchor='w',pady=(8,0))
        api=tk.Frame(self.settings_tab,bg=COLORS['panel'],padx=18,pady=15); api.pack(anchor='nw',padx=18,pady=(0,12))
        self.label(api,'eBay Browse API credentials',bg=COLORS['panel'],font=('Segoe UI Semibold',11)).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,8))
        self.label(api,'App ID (Client ID)',bg=COLORS['panel']).grid(row=1,column=0,sticky='w',pady=5,padx=(0,20)); self.ebay_client_id=self.entry(api,'',44); self.ebay_client_id.grid(row=1,column=1,sticky='w',pady=5)
        self.label(api,'Cert ID (Client Secret)',bg=COLORS['panel']).grid(row=2,column=0,sticky='w',pady=5); self.ebay_client_secret=self.entry(api,'',44); self.ebay_client_secret.configure(show='•'); self.ebay_client_secret.grid(row=2,column=1,sticky='w',pady=5)
        self.btn(api,'Save encrypted eBay credentials',self.save_ebay_credentials,True).grid(row=3,column=1,sticky='w',pady=(9,0))
        self.btn(api,'Test saved credentials',self.test_ebay_credentials).grid(row=3,column=1,sticky='e',pady=(9,0))
        self.label(api,'Create keys at developer.ebay.com. Credentials are encrypted for this Windows user; never share the ZIP containing your local credentials.',bg=COLORS['panel'],fg=COLORS['muted'],wraplength=780,justify='left').grid(row=4,column=0,columnspan=2,sticky='w',pady=(9,0))
        updates=tk.Frame(self.settings_tab,bg=COLORS['panel'],padx=18,pady=15); updates.pack(anchor='nw',padx=18,pady=(0,12))
        self.label(updates,'FlipStation updates',bg=COLORS['panel'],font=('Segoe UI Semibold',11)).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,8))
        self.label(updates,'Installed version',bg=COLORS['panel']).grid(row=1,column=0,sticky='w',pady=5,padx=(0,20))
        self.label(updates,BUILD_LABEL,bg=COLORS['mint'],fg='#58D99A',font=('Segoe UI Semibold',10),padx=9,pady=4).grid(row=1,column=1,sticky='w',pady=5)
        self.label(updates,'GitHub release repository',bg=COLORS['panel']).grid(row=2,column=0,sticky='w',pady=5)
        self.update_repo_entry=self.entry(updates,self.store.setting('update_repo'),38); self.update_repo_entry.grid(row=2,column=1,sticky='w',pady=5)
        self.btn(updates,'Save update channel',self.save_update_channel,True).grid(row=3,column=1,sticky='w',pady=(8,0))
        self.label(updates,'Default channel: CLoos2332/FlipStation. The public repository and first release must be published before checks can succeed. Once available, the top button checks and installs updates; downloads are SHA-256 verified and local data stays outside the install folder.',bg=COLORS['panel'],fg=COLORS['muted'],wraplength=790,justify='left').grid(row=4,column=0,columnspan=2,sticky='w',pady=(10,0))
        warning=tk.Frame(self.settings_tab,bg=COLORS['yellow'],padx=16,pady=13); warning.pack(fill='x',padx=18,pady=18); self.label(warning,'Live purchasing is not enabled in this MVP.',bg=COLORS['yellow'],fg='#E1BD70',font=('Segoe UI Semibold',10)).pack(anchor='w'); self.label(warning,'Retailer checkout requires supported, authorized integrations, retailer-specific terms review, secure payment tokenization and explicit per-product spending limits. Never paste card numbers or passwords into this app.',bg=COLORS['yellow'],fg='#CDBB91',wraplength=850,justify='left').pack(anchor='w',pady=(5,0))

    def clear_cache_action(self):
        app_dir=os.path.dirname(os.path.abspath(__file__))
        try:
            summary=preview_cache_clear(app_dir,APP_DIR)
        except Exception as exc:
            messagebox.showerror('Cache Clear could not scan',f'No files were changed.\n\n{exc}')
            return
        if not summary['files']:
            messagebox.showinfo('Cache Clear','No eligible cache files or verified duplicate copies were found. Your application and personal data were left untouched.')
            return
        mb=summary['bytes'] / (1024*1024)
        prompt=(f"Cache Clear found {summary['cache_files']} cache/temp file(s) and "
                f"{summary['duplicate_files']} verified duplicate copy/copies.\n\n"
                f"Estimated space to recover: {mb:.2f} MB.\n\n"
                "FlipStation will automatically keep one verified copy and remove only eligible cache/temp files and redundant identical copies.\n\n"
                "Your products, sold comps, feed history, credentials, settings, hidden configuration, backups, old versions and required application files will be preserved.\n\nProceed?")
        if not messagebox.askyesno('Confirm Cache Clear',prompt,icon='warning'):
            return
        try:
            result=clear_cache(app_dir,APP_DIR)
        except Exception as exc:
            messagebox.showerror('Cache Clear failed',f'No intentional user data was targeted.\n\n{exc}')
            return
        recovered=result['bytes_removed']/(1024*1024)
        message=(f"Cache Clear finished.\n\nRemoved {result['removed_count']} eligible file(s).\n"
                 f"Space recovered: {recovered:.2f} MB.")
        if result['errors']:
            message+=f"\n\n{len(result['errors'])} item(s) could not be removed. First issue: {result['errors'][0]}"
            messagebox.showwarning('Cache Clear finished with warnings',message)
        else:
            messagebox.showinfo('Cache Clear complete',message)

    def save_update_channel(self):
        repo=self.update_repo_entry.get().strip()
        if repo and not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo):
            messagebox.showerror('Invalid update repository','Enter the public GitHub repository in owner/repository format, for example yourname/FlipStation.'); return
        self.store.set_setting('update_repo',repo)
        messagebox.showinfo('Update channel saved','The update repository has been saved. The repository must be public and have a published FlipStation release before update checks can succeed.')

    def _poll_ui_queue(self):
        if self._closing:
            return
        try:
            while True:
                callback=self._ui_queue.get_nowait()
                callback()
        except queue.Empty:
            pass
        except tk.TclError:
            return
        if not self._closing:
            self.after(150,self._poll_ui_queue)

    def check_for_updates(self):
        repo=self.store.setting('update_repo').strip() or UPDATE_REPOSITORY
        if not repo:
            messagebox.showinfo('Update channel not configured','Open Settings → FlipStation updates and confirm the GitHub release repository. The default is CLoos2332/FlipStation.'); self.nb.select(self.settings_tab); return
        self.update_button.configure(state='disabled',text='Checking…')
        def worker():
            try:
                release=check_latest_release(repo)
                if release is None:
                    result=('current',None)
                else:
                    result=('available',release)
            except NoPublishedReleaseError as exc:
                result=('no_release',str(exc))
            except Exception as exc:
                result=('error',str(exc))
            def finish():
                if self._closing: return
                self.update_button.configure(state='normal',text='↻  Check for updates')
                if result[0]=='current':
                    messagebox.showinfo('FlipStation is up to date',f'You are running {BUILD_LABEL}, the latest release available in {repo}.')
                elif result[0]=='no_release':
                    messagebox.showinfo('Update channel connected',str(result[1]))
                elif result[0]=='error':
                    messagebox.showerror('Update check failed',str(result[1]))
                else:
                    release=result[1]
                    if messagebox.askyesno('Update available',f'FlipStation v{release.version} is available. You have {BUILD_LABEL}.\n\nDownload, verify and install the update now? Your local product and comparable database will be preserved.'):
                        self.install_release(release)
            self._ui_queue.put(finish)
        threading.Thread(target=worker,daemon=True,name='FlipStation-update-check').start()

    def install_release(self,release):
        self.update_button.configure(state='disabled',text='Downloading…')
        def worker():
            archive=None; error=None
            try:
                archive=download_verified_release(release)
            except Exception as exc:
                error=str(exc)
            def finish():
                if self._closing: return
                if error:
                    self.update_button.configure(state='normal',text='↻  Check for updates')
                    messagebox.showerror('Update could not be installed',error); return
                try:
                    helper_source=os.path.join(os.path.dirname(__file__),'update_helper.py')
                    helper_dir=tempfile.mkdtemp(prefix='flipstation-updater-')
                    helper_copy=os.path.join(helper_dir,'update_helper.py')
                    shutil.copy2(helper_source,helper_copy)
                    python_exe=sys.executable
                    if os.path.basename(python_exe).lower()=='pythonw.exe':
                        candidate=os.path.join(os.path.dirname(python_exe),'python.exe')
                        if os.path.exists(candidate): python_exe=candidate
                    flags=getattr(subprocess,'DETACHED_PROCESS',0x00000008) | getattr(subprocess,'CREATE_NO_WINDOW',0x08000000)
                    subprocess.Popen([python_exe,helper_copy,archive,os.path.dirname(__file__),str(os.getpid()),release.version],cwd=helper_dir,creationflags=flags,close_fds=True)
                    self._closing=True
                    try: self.store.db.close()
                    finally: self.destroy()
                except Exception as exc:
                    self.update_button.configure(state='normal',text='↻  Check for updates')
                    messagebox.showerror('Could not start updater',str(exc))
            self._ui_queue.put(finish)
        threading.Thread(target=worker,daemon=True,name='FlipStation-update-download').start()

    def save_ebay_credentials(self):
        client_id=self.ebay_client_id.get().strip(); secret=self.ebay_client_secret.get().strip()
        if not client_id or not secret:
            messagebox.showerror('Missing credentials','Enter both eBay App ID and Cert ID.'); return
        try:
            save_credentials(os.path.join(APP_DIR,'ebay_credentials.dpapi'),client_id,secret)
            self.ebay_client_secret.delete(0,'end')
            messagebox.showinfo('Credentials saved','eBay credentials were encrypted with Windows DPAPI for this Windows user.')
        except Exception as ex: messagebox.showerror('Could not save credentials',str(ex))


    def test_ebay_credentials(self):
        cred_path=os.path.join(APP_DIR,'ebay_credentials.dpapi')
        if not os.path.exists(cred_path):
            messagebox.showinfo('No saved credentials','Save your eBay App ID and Cert ID first.'); return
        self.ebay_test_button_state('Testing eBay connection…')
        def worker():
            try:
                client_id,secret=load_credentials(cred_path)
                get_app_token(client_id,secret)
                result='Connection successful. eBay returned an application access token.'
                ok=True
            except Exception as ex:
                result=str(ex); ok=False
            def finish():
                if self._closing:return
                self.ebay_test_button_state('Test saved credentials')
                if ok: messagebox.showinfo('eBay connection successful',result)
                else: messagebox.showerror('eBay connection failed',result)
            self.after(0,finish)
        threading.Thread(target=worker,daemon=True).start()

    def ebay_test_button_state(self,text):
        self.market_status.config(text=text) if hasattr(self,'market_status') else None

    def get_metrics(self,p,comps=None):
        return calculate_metrics(dict(p), comps if comps is not None else [dict(c) for c in self.store.comps(p['id'])])
    def get_deal_score(self,p,comps=None):
        comps=comps if comps is not None else [dict(c) for c in self.store.comps(p['id'])]
        return score_deal(p['buy_price'],comps,fee_pct=p['fee_pct'],fee_fixed=p['fee_fixed'],shipping_cost=p['outbound_shipping'],condition=p['condition'],min_comps=p['min_comps'],max_comp_age=p['max_comp_age'])
    def show_selected_score(self):
        self.on_product_select()
        p=self.store.product(self.selected_id) if self.selected_id else None
        if not p:
            messagebox.showinfo('Select a product','Choose a watched product first.'); return
        result=self.get_deal_score(p)
        score=f"{result['score']}/100" if result['score'] is not None else 'Not scored'
        maxima={'net_profit':25,'roi':15,'comparable_count':15,'recency':10,'price_consistency':15,'recent_sales':10,'evidence_quality':10}
        labels={'net_profit':'Expected net profit','roi':'ROI','comparable_count':'Comparable count','recency':'Sale recency','price_consistency':'Price consistency','recent_sales':'Recent sold demand','evidence_quality':'Evidence quality'}
        breakdown='\n'.join(f"• {labels[key]}: {points}/{maxima[key]}" for key,points in result['components'].items()) or 'No score components: sold evidence is insufficient.'
        messagebox.showinfo(f"Deal score — {p['name']}",f"{result['classification']}  •  {score}\n\nScore breakdown\n{breakdown}\n\nEvidence\n"+'\n'.join(f"• {reason}" for reason in result['reasons']))
    def refresh_all(self): self.refresh_products(); self.refresh_comps(); self.refresh_dashboard(); self.refresh_scanner(); self.refresh_inventory()
    def refresh_products(self):
        for x in self.prod_tree.get_children(): self.prod_tree.delete(x)
        for p in self.store.products():
            comps=[dict(c) for c in self.store.comps(p['id'])]; m=self.get_metrics(p,comps); score=self.get_deal_score(p,comps); opportunity=score['classification']
            query=self.product_search.get().strip().casefold() if hasattr(self,'product_search') else ''
            if query and query not in ' '.join(str(p[key] or '') for key in ('name','sku','category','retailer')).casefold(): continue
            chosen=self.product_score_filter.get() if hasattr(self,'product_score_filter') else 'All opportunities'
            if chosen!='All opportunities' and opportunity!=chosen: continue
            shown_score=f"{score['score']}" if score['score'] is not None else '—'; tag='strong' if opportunity=='Strong opportunity' else ('eligible' if m['decision']=='Eligible for review' else 'blocked'); self.prod_tree.insert('', 'end', iid=str(p['id']), values=(p['name'],p['retailer'] or '—',f"${p['buy_price']:.2f}",f"${m['conservative']:.2f}" if m['n'] else '—',f"${m['profit']:.2f}" if m['profit'] is not None else '—',f"{m['roi']:.1f}%" if m['roi'] is not None else '—',m['n'],m['decision'],shown_score,opportunity),tags=(tag,))
        names=[f"{p['id']} | {p['name']}" for p in self.store.products()]; self.comp_product['values']=names
        if names and not self.comp_product.get(): self.comp_product.current(0)
    def refresh_comps(self):
        for x in self.comp_tree.get_children(): self.comp_tree.delete(x)
        raw=self.comp_product.get(); pid=int(raw.split('|',1)[0]) if raw else None
        if not pid: self.comp_summary.config(text='Add a product first, then select it here.'); return
        p=self.store.product(pid); m=self.get_metrics(p); total_comps=len(self.store.comps(pid))
        self.comp_summary.config(text=f"{p['name']}  •  {m['n']} / {total_comps} sales included  •  Median ${m['median']:.2f}  •  Average ${m['mean']:.2f}  •  Conservative estimate ${m['conservative']:.2f}  •  Estimated net ${m['profit']:.2f}  •  {m['outliers']} price outlier(s) excluded  •  {m['confidence']}" if m['n'] else f"{p['name']}  •  No qualifying comps yet ({total_comps} stored; excluded records are labeled below).")
        comps=self.store.comps(pid)
        included_prices=sorted((float(c['sold_price'])+float(c['buyer_shipping'] or 0),int(c['id'])) for c in comps if comparable_status(dict(c),int(p['max_comp_age']),product_condition=p['condition'])=='Included')
        outlier_positions=outlier_indices([price for price,_ in included_prices])
        outlier_ids={comp_id for index,(_,comp_id) in enumerate(included_prices) if index in outlier_positions}
        for c in comps:
            status=comparable_status(dict(c),int(p['max_comp_age']),product_condition=p['condition'])
            if status=='Included' and int(c['id']) in outlier_ids: status='Price outlier (excluded)'
            self.comp_tree.insert('', 'end',iid=str(c['id']),values=(c['sold_date'],c['marketplace'],f"${c['sold_price']:.2f}",f"${c['buyer_shipping']:.2f}",c['condition'] or 'Unknown','Exact' if c['exact_match'] else 'Review',status,c['source_type'].upper(),c['source_checked_at'] or 'Legacy record',c['url'] or ''),tags=('included' if status=='Included' else 'excluded',))
    def refresh_dashboard(self):
        ps=self.store.products(); eligible=0; total=0; vals=[]
        for p in ps:
            comps=self.store.comps(p['id']); m=self.get_metrics(p,comps); score=self.get_deal_score(p,comps)
            if m['profit'] is not None:
                total+=1
                if score['score'] is not None: vals.append((p,m,score))
                if m['decision']=='Eligible for review': eligible+=1
        items=self.store.inventory.list_items()
        sold=[item for item in items if item['status']=='Sold']
        realized=sum(float(item['realized_profit'] or 0) for item in sold)
        values=[(str(len(ps)),'Products watched','Saved product records'),(str(eligible),'Pass buying rules','Profit + evidence thresholds'),(str(sum(1 for item in items if item['status'] not in ('Sold','Returned','Cancelled'))),'Active inventory','Acquired, listed, or researching'),(f"${realized:,.0f}",'Realized net','Recorded sold transactions')]
        for c,(value,title,sub) in zip(self.kpi,values):
            children=c.winfo_children(); labels=[child for child in children if isinstance(child,tk.Label)]
            labels[0].config(text=title.upper()); labels[1].config(text=value); labels[2].config(text=sub)
        for x in self.eligible.get_children(): self.eligible.delete(x)
        vals.sort(key=lambda item:(item[2]['score'] is not None,item[2]['score'] or -1),reverse=True)
        for p,m,score in vals[:8]:
            roi_text=f"{score['expected_roi']:.1f}%" if score['expected_roi'] is not None else '—'
            self.eligible.insert('','end',values=(p['name'],f"${score['expected_net_profit']:.2f}",roi_text,score['qualifying_comps'],score['score'] if score['score'] is not None else '—',score['classification']),tags=('eligible',))
        for child in self.pipeline_rows.winfo_children(): child.destroy()
        counts={status:sum(1 for item in items if item['status']==status) for status in STATUSES}
        maximum=max(counts.values(),default=0)
        for status in STATUSES:
            row=tk.Frame(self.pipeline_rows,bg=COLORS['panel']); row.pack(fill='x',pady=1)
            tk.Frame(row,bg={'Purchased':COLORS['blue'],'Researching':COLORS['violet'],'Ready to List':COLORS['green'],'Listed':COLORS['blue'],'Sold':COLORS['success'],'Returned':COLORS['red'],'Cancelled':COLORS['muted']}[status],width=3,height=18).pack(side='left',fill='y',padx=(0,8))
            labels=tk.Frame(row,bg=COLORS['panel']); labels.pack(side='left',fill='x',expand=True)
            self.label(labels,status,bg=COLORS['panel'],font=('Segoe UI Semibold',7)).pack(anchor='w')
            bar=tk.Canvas(labels,bg=COLORS['panel2'],height=2,bd=0,highlightthickness=0); bar.pack(fill='x',pady=(1,0)); bar.update_idletasks()
            if maximum: bar.create_rectangle(0,0,max(3,int(bar.winfo_width()*counts[status]/maximum)),2,fill=COLORS['blue'],outline='')
            self.label(row,str(counts[status]),bg=COLORS['panel'],fg=COLORS['ink'],font=('Segoe UI Semibold',10)).pack(side='right',padx=(8,2))
        self._draw_market_trend()

    def _draw_market_trend(self):
        canvas=getattr(self,'trend_canvas',None)
        if canvas is None or not canvas.winfo_exists(): return
        canvas.delete('all'); width=max(canvas.winfo_width(),300); height=max(canvas.winfo_height(),150)
        today=date.today(); start=(today.replace(day=1)-timedelta(days=150)).replace(day=1)
        months=[]
        for offset in range(6):
            month=start.month+offset; year=start.year+(month-1)//12; month=(month-1)%12+1
            months.append((year,month))
        samples={key:[] for key in months}
        for product in self.store.products():
            for comp in self.store.comps(product['id']):
                try: sold=date.fromisoformat(comp['sold_date']); value=float(comp['sold_price'])+float(comp['buyer_shipping'] or 0)
                except (ValueError,TypeError): continue
                key=(sold.year,sold.month)
                if key in samples and comparable_status(dict(comp),int(product['max_comp_age']),today=today,product_condition=product['condition'])=='Included': samples[key].append(value)
        values=[median(samples[key]) if samples[key] else None for key in months]
        if not any(value is not None for value in values):
            canvas.create_text(width/2,height/2-7,text='No qualifying sold-price history yet',fill=COLORS['text'],font=('Segoe UI Semibold',10))
            canvas.create_text(width/2,height/2+14,text='Add confirmed completed sales to build this trend.',fill=COLORS['muted'],font=('Segoe UI',9))
            return
        left,right,top,bottom=36,width-12,14,height-25
        numeric=[value for value in values if value is not None]; low=min(numeric); high=max(numeric); spread=max(high-low,1.0)
        for step in range(3):
            y=top+(bottom-top)*step/2
            amount=high-spread*step/2
            canvas.create_line(left,y,right,y,fill=COLORS['line'])
            canvas.create_text(left-5,y,text=f"${amount:,.0f}",anchor='e',fill=COLORS['muted'],font=('Segoe UI',7))
        points=[]
        for index,value in enumerate(values):
            x=left+(right-left)*index/5
            canvas.create_text(x,bottom+12,text=datetime(months[index][0],months[index][1],1).strftime('%b'),fill=COLORS['muted'],font=('Segoe UI',8))
            if value is not None:
                y=bottom-(value-low)/spread*(bottom-top)
                points.append((x,y,value,index))
        for first,second in zip(points,points[1:]): canvas.create_line(first[0],first[1],second[0],second[1],fill=COLORS['blue'],width=2,smooth=True)
        for x,y,value,index in points:
            canvas.create_oval(x-4,y-4,x+4,y+4,fill=COLORS['green'],outline=COLORS['panel'],width=1)
            canvas.create_text(x,y-12,text=f"${value:,.0f}",fill=COLORS['ink'],font=('Segoe UI Semibold',8))
    def product_dialog(self,p=None):
        win=tk.Toplevel(self); win.title('Edit product' if p else 'Add product'); win.configure(bg=COLORS['bg']); win.geometry('570x690'); win.transient(self); win.grab_set(); fields=[('Product name','name',''),('SKU / UPC','sku',''),('Category','category',''),('Retailer','retailer',''),('Product URL','url',''),('Purchase price ($)','buy_price','0'),('Quantity','quantity','1'),('Marketplace fee (%)','fee_pct','13.25'),('Fixed fees ($)','fee_fixed','0'),('Outbound shipping ($)','outbound_shipping','0'),('Minimum net profit ($)','min_profit',self.store.setting('min_profit')),('Minimum ROI (%)','min_roi',self.store.setting('min_roi')),('Minimum exact comps','min_comps',self.store.setting('min_comps')),('Maximum comp age (days)','max_comp_age',self.store.setting('max_comp_age')),('Condition / variation','condition','')]; entries={}; wrap=tk.Frame(win,bg=COLORS['bg'],padx=22,pady=18); wrap.pack(fill='both',expand=True); self.label(wrap,'Product details',bg=COLORS['bg'],font=('Segoe UI Semibold',15)).pack(anchor='w',pady=(0,12)); grid=tk.Frame(wrap,bg=COLORS['bg']); grid.pack(fill='both',expand=True)
        for i,(lab,key,default) in enumerate(fields):
            self.label(grid,lab,bg=COLORS['bg']).grid(row=i,column=0,sticky='w',pady=5,padx=(0,14)); val=p[key] if p else default; e=self.entry(grid,val,36); e.grid(row=i,column=1,sticky='ew',pady=5); entries[key]=e
        grid.columnconfigure(1,weight=1)
        def save():
            try:
                vals=[entries[k].get().strip() for k in ['name','sku','category','retailer','url']]+[float(entries[k].get() or 0) for k in ['buy_price']]+[int(entries['quantity'].get() or 1)]+[float(entries[k].get() or 0) for k in ['fee_pct','fee_fixed','outbound_shipping','min_profit','min_roi']]+[int(entries[k].get() or 0) for k in ['min_comps','max_comp_age']]+[entries['condition'].get().strip()]
                if not vals[0]: raise ValueError('Product name is required.')
                if vals[4] and (urlparse(vals[4]).scheme not in ('http','https') or not urlparse(vals[4]).netloc): raise ValueError('Product URL must be a valid http or https link.')
                if not all(math.isfinite(float(x)) for x in vals[5:12]): raise ValueError('Numeric product values must be finite numbers.')
                if vals[5]<0 or vals[6]<1: raise ValueError('Purchase price must be nonnegative and quantity at least 1.')
                if not 0<=vals[7]<=100: raise ValueError('Marketplace fee percentage must be between 0 and 100.')
                if any(x<0 for x in vals[8:]): raise ValueError('Fees, shipping and buying thresholds cannot be negative.')
                if vals[12]<1 or vals[13]<1: raise ValueError('Minimum comps and maximum comp age must both be at least 1.')
                self.store.update_product(p['id'],vals) if p else self.store.add_product(vals); win.destroy(); self.refresh_all()
            except Exception as ex: messagebox.showerror('Check product details',str(ex),parent=win)
        self.btn(wrap,'Save product',save,True).pack(anchor='e',pady=(10,0))
    def add_product_dialog(self): self.product_dialog()
    def on_product_select(self,e=None):
        sel=self.prod_tree.selection(); self.selected_id=int(sel[0]) if sel else None
    def edit_selected(self):
        self.on_product_select();
        if self.selected_id: self.product_dialog(self.store.product(self.selected_id))
        else: messagebox.showinfo('Select a product','Choose a product first.')
    def delete_selected(self):
        self.on_product_select()
        if self.selected_id and messagebox.askyesno('Delete product','Delete this product and all its comparable sales?'): self.store.delete_product(self.selected_id); self.selected_id=None; self.refresh_all()
    def open_product_url(self):
        self.on_product_select(); p=self.store.product(self.selected_id) if self.selected_id else None
        if p and p['url']: self.open_external_url(p['url'])
        else: messagebox.showinfo('No URL','Select a product with a saved URL.')

    def open_external_url(self,url):
        parsed=urlparse((url or '').strip())
        if parsed.scheme not in ('http','https') or not parsed.netloc:
            messagebox.showwarning('Invalid link','Only valid http or https links can be opened.'); return False
        webbrowser.open(url); return True
    def add_comp_dialog(self):
        raw=self.comp_product.get(); pid=int(raw.split('|',1)[0]) if raw else None
        if not pid: messagebox.showinfo('Select product','Choose a product first.'); return
        win=tk.Toplevel(self); win.title('Add sold comparable'); win.configure(bg=COLORS['bg']); win.geometry('500x430'); win.transient(self); win.grab_set(); form=tk.Frame(win,bg=COLORS['bg'],padx=22,pady=18); form.pack(fill='both',expand=True); fields=[('Sold date (YYYY-MM-DD)','date',date.today().isoformat()),('Marketplace','marketplace','eBay'),('Sold price ($)','price','0'),('Buyer-paid shipping ($)','shipping','0'),('Condition / variation','condition','New'),('Source listing URL','url','')]; es={}
        for i,(lab,k,v) in enumerate(fields): self.label(form,lab,bg=COLORS['bg']).grid(row=i,column=0,sticky='w',pady=8,padx=(0,12)); e=self.entry(form,v,34); e.grid(row=i,column=1,pady=8); es[k]=e
        exact=tk.IntVar(value=1); tk.Checkbutton(form,text='Exact product / condition / variation match',variable=exact,bg=COLORS['bg'],fg=COLORS['text'],selectcolor=COLORS['panel2'],activebackground=COLORS['bg']).grid(row=6,column=0,columnspan=2,sticky='w',pady=10)
        def save():
            try:
                sold_day=date.fromisoformat(es['date'].get()); price=float(es['price'].get()); ship=float(es['shipping'].get());
                if sold_day>date.today(): raise ValueError('Sold date cannot be in the future.')
                if not es['marketplace'].get().strip(): raise ValueError('Marketplace is required.')
                comp_url=es['url'].get().strip()
                if comp_url and (urlparse(comp_url).scheme not in ('http','https') or not urlparse(comp_url).netloc): raise ValueError('Source URL must be a valid http or https link.')
                if not math.isfinite(price) or not math.isfinite(ship) or price<0 or ship<0: raise ValueError('Prices must be finite and nonnegative.')
                added=self.store.add_comp((pid,es['date'].get(),es['marketplace'].get(),price,ship,es['condition'].get(),exact.get(),comp_url)); win.destroy(); self.refresh_all()
                if not added: messagebox.showinfo('Duplicate comparable','That sale is already recorded for this product.')
            except Exception as ex: messagebox.showerror('Invalid comparable',str(ex),parent=win)
        self.btn(form,'Save comparable',save,True).grid(row=7,column=1,sticky='e',pady=10)
    def delete_comp(self):
        sel=self.comp_tree.selection()
        if sel: self.store.delete_comp(int(sel[0])); self.refresh_all()
    def import_comps(self):
        raw=self.comp_product.get(); pid=int(raw.split('|',1)[0]) if raw else None
        if not pid: messagebox.showinfo('Select product','Choose a product first.'); return
        path=filedialog.askopenfilename(filetypes=[('CSV files','*.csv')])
        if not path:return
        rows=[]
        try:
            with open(path,newline='',encoding='utf-8-sig') as f:
                reader=csv.DictReader(f); required={'sold_date','marketplace','sold_price'}
                if not required.issubset(set(reader.fieldnames or [])): raise ValueError('CSV needs columns: sold_date, marketplace, sold_price. Optional: buyer_shipping, condition, exact_match, url.')
                for r in reader:
                    sold_day=date.fromisoformat(r['sold_date']); price=float(r['sold_price']); ship=float(r.get('buyer_shipping') or 0)
                    exact=int(r.get('exact_match') or 1)
                    if sold_day>date.today() or not math.isfinite(price) or not math.isfinite(ship) or price<0 or ship<0: raise ValueError(f'Invalid date or non-finite/negative price on CSV row {reader.line_num}.')
                    if exact not in (0,1): raise ValueError(f'exact_match must be 0 or 1 on CSV row {reader.line_num}.')
                    source_url=(r.get('url') or '').strip()
                    if source_url and (urlparse(source_url).scheme not in ('http','https') or not urlparse(source_url).netloc): raise ValueError(f'URL must be http or https on CSV row {reader.line_num}.')
                    if not r.get('marketplace','').strip(): raise ValueError(f'Marketplace is blank on CSV row {reader.line_num}.')
                    rows.append((pid,r['sold_date'],r['marketplace'].strip(),price,ship,r.get('condition','Unknown'),exact,source_url))
            if not rows: raise ValueError('The CSV contains no comparable rows.')
            inserted=self.store.add_comps_batch(rows)
            self.refresh_all(); messagebox.showinfo('Import complete',f'Added {inserted} new comparable sale(s). Skipped {len(rows)-inserted} duplicate row(s). Verify source and match quality before relying on them.')
        except Exception as ex: messagebox.showerror('CSV import failed',str(ex))
    def save_settings(self):
        try:
            validated={}
            for k,e in self.settings_entries.items():
                v=float(e.get()) if k in ('min_profit','min_roi') else int(e.get())
                if not math.isfinite(float(v)) or v<0: raise ValueError('Rules must be finite and nonnegative.')
                if k in ('min_comps','max_comp_age') and v<1: raise ValueError('Minimum comps and maximum comp age must be at least 1.')
                validated[k]=v
            with self.store.db:
                for k,v in validated.items(): self.store.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(k,str(v)))
                self.store.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',('auto_mode','Review only'))
            self.refresh_all(); messagebox.showinfo('Saved','Buying rules saved. AutoBuy remains a review queue until an authorized retailer checkout integration is available.')
        except Exception as ex: messagebox.showerror('Invalid settings',str(ex))

if __name__=='__main__':
    app=FlipStation(); app.mainloop()
