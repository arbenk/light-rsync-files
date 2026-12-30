import sys,os,re,winreg,tempfile,subprocess,time,json
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtWidgets import *
import ctypes
from ctypes import wintypes
VERSION="V2.0"

class DataBlob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.c_void_p)]

def protectLogin(data,decode=False):
    """Windows DPAPI, current user only. Never prompt or use machine scope."""
    buf=ctypes.create_string_buffer(data)
    source=DataBlob(len(data),ctypes.cast(buf,ctypes.c_void_p))
    output=DataBlob()
    api=ctypes.WinDLL('crypt32',use_last_error=True)
    fn=api.CryptUnprotectData if decode else api.CryptProtectData
    fn.argtypes=[ctypes.POINTER(DataBlob),ctypes.c_void_p,ctypes.c_void_p,
                 ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(DataBlob)]
    fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(output)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:return ctypes.string_at(output.data,output.size)
    finally:
        ctypes.memset(output.data,0,output.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))


META='.rsynclink'
ROOT=Path(sys.executable if getattr(sys,'frozen',False) else __file__).parent
BIN=ROOT/'engine' if (ROOT/'engine').exists() else ROOT/'dist/engine'
DATA=Path(os.environ['LOCALAPPDATA'])/'LightRsyncFiles'
def unix(p):
    p=str(p).replace('\\','/')
    return '/cygdrive/'+p[0].lower()+p[2:] if p[1:2]==':' else p
def size(n):
    for unit in ['B','KB','MB','GB','TB']:
        if n<1024 or unit=='TB':return f'{n:g} {unit}' if unit=='B' else f'{n:.1f} {unit}'
        n/=1024
def stamp(p):
    try:
        s=os.stat(p)
        return [s.st_mtime_ns,s.st_size] if os.path.isfile(p) else None
    except OSError:return None
def valid(s):
    return bool(s and s not in ('.','..','.light-rsync-partial') and not re.search(r'[<>:"/\\|?*\x00-\x1f]',s) and not s.endswith((' ','.')) and not os.path.isreserved(s))
def parse(raw):
    files={}; folders=set()
    for line in raw.splitlines():
        m=re.match(r'^([d-])\S+\s+([\d,]+) (\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) (.+)$',line)
        if not m:continue
        typ,n,t,k=m.groups()
        if '.light-rsync-partial' in k.split('/') or not all(map(valid,k.split('/'))):continue
        if typ=='d':folders.add(k)
        else:files[k]=(int(n.replace(',','')),t)
    return files,folders
from PySide6.QtSvg import QSvgRenderer
from functools import lru_cache

@lru_cache(maxsize=48)
def glyph(kind,n=24,color='#5184ff'):
    paths={
    'badge':'''<defs><linearGradient id="blue" x2=".5" y2="1"><stop stop-color="#58c4ff"/><stop offset="1" stop-color="#385ceb"/></linearGradient></defs>
    <path fill="url(#blue)" d="M15 1.4A11 11 0 1 0 22.6 9Z"/>
    <path fill="#c1edff" d="M15 1.4L22.6 9H17Q15 9 15 7Z"/>
    <path fill="white" d="M13.4 4L6 13.6H11L9.6 20.5L17.5 10.5H12Z"/>''',
    'app':'''<defs><linearGradient id="g" x2="0.6" y2="1"><stop stop-color="#70d9ff"/><stop offset="1" stop-color="#4261ef"/></linearGradient></defs>
    <path fill="url(#g)" stroke="#385de7" stroke-width=".5" d="M6 1H14L21 8V19Q21 23 17 23H6Q2 23 2 19V5Q2 1 6 1"/>
    <path fill="#d5f5ff" d="M14 1V6Q14 8 16 8H21Z"/>
    <path fill="white" d="M12.8 4L5.6 14H10.6L9.4 21L17.7 10.4H12Z"/>''',
    'held':'<circle cx="18" cy="17.9" r="5.8" fill="#f43f51" stroke="white" stroke-width="1.2"/><path stroke="white" stroke-width="1.8" stroke-linecap="round" d="M16.5 15.8V20M19.5 15.8V20"/>',
    'linked':'<path fill="#348bff" stroke="#348bff" stroke-linejoin="round" d="M14 2L4.5 14H11L9.5 22L19.5 10H13Z"/>',
    'missing':'<path fill="#ffab39" d="M10 3Q12 0 14 3L23 19Q24 22 21 22H3Q0 22 1 19Z"/><path stroke="white" stroke-width="2.4" stroke-linecap="round" d="M12 9V14M12 18v.1"/>',
    'remote':'<circle cx="12" cy="12" r="10.5" fill="#a2afc4"/><path fill="none" stroke="white" stroke-linecap="round" stroke-width="2.2" d="M8.8 9Q9 6.4 12 6.4C16 6.4 16.5 10.5 13.5 12Q12 12.7 12 14M12 17.5v.1"/>',
    'filtered':'<path fill="#5487ff" d="M3 4H21L14 13V19L10 21V13Z"/><path stroke="#14b886" d="M16 17L18 19L22 14"/>',
    'filter':'<path d="M3 4H21L14 13V19L10 21V13Z"/>',
    'search':'<circle cx="10" cy="10" r="6.7"/><path d="M15 15L21 21"/>',
    'back':'<path d="M20 12H4M11 5L4 12L11 19"/>',
    'pause':'<path stroke-width="3.3" d="M8 5V19M16 5V19"/>',
    'play':'<path d="M6 4L20 12L6 20Z"/>',
    'refresh':'<path d="M20 10A8 8 0 1 0 19 16M20 4V10H14"/>',
    'folder':'<path d="M2 7V5Q2 3 4 3H9L12 6H20Q22 6 22 8V18Q22 20 20 20H4Q2 20 2 18V7ZM12 10V16M9 13H15"/>',
    'upload':'<path d="M12 16V3M6 9L12 3L18 9M4 16V20H20V16"/>',
    'moon':'<path d="M20.6 14A9 9 0 0 1 10 3.4A9 9 0 1 0 20.6 14Z"/>',
    'sun':'<circle cx="12" cy="12" r="4"/><path d="M12 2V4M12 20V22M2 12H4M20 12H22M5 5L6.5 6.5M17.5 17.5L19 19M5 19L6.5 17.5M17.5 6.5L19 5"/>',
    'settings':'<path d="M3 7H6M12 7H21M3 17H12M18 17H21"/><circle cx="9" cy="7" r="3"/><circle cx="15" cy="17" r="3"/>',
    }
    content=paths['linked']+paths['held'] if kind=='held' else paths[kind]
    if kind not in ('badge','app','held','linked','remote','missing'):
        content=f'<g fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{content}</g>'
    svg=QSvgRenderer(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{content}</svg>'.encode())
    pix=QPixmap(n*2,n*2);pix.fill(Qt.transparent)
    p=QPainter(pix);svg.render(p);p.end();pix.setDevicePixelRatio(2)
    return pix

def appIcon():
    icon=QIcon()
    for n in (16,24,32,48,64,128):icon.addPixmap(glyph('badge',n))
    return icon

def button(label,fn,style=''):
    b=QPushButton(label);b.setObjectName(style);b.clicked.connect(lambda:fn());return b
def row(*items):
    h=QHBoxLayout();h.setSpacing(7)
    for i in items:
        if i is None:h.addStretch()
        else:h.addWidget(i)
    return h
def label(t,name=''):
    w=QLabel(t);w.setTextFormat(Qt.PlainText);w.setObjectName(name);return w
class Float(QWidget):
    def __init__(self,w):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.w=w;self.setAttribute(Qt.WA_TranslucentBackground);self.setFixedSize(116,32)
        self.move(QApplication.primaryScreen().availableGeometry().right()-146,160)
        self.setText('等待登录')
    def setText(self,text):
        self.setToolTip(text)
        self.caption=text.split('·')[0].strip()
        if text.startswith(('↑','↓')):
            self.caption=text[0]+'  '+text.split()[-1]
        elif len(self.caption)>6:self.caption='处理中'
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        dark=self.w.cfg.get('dark',False)
        p.setPen(QPen(QColor('#46587b' if dark else '#c9dafa'),1))
        p.setBrush(QColor('#202c44' if dark else '#f7fbff'))
        p.drawRoundedRect(QRectF(0.5,0.5,115,31),15.5,15.5)
        font=QFont('Microsoft YaHei UI');font.setPixelSize(12);font.setBold(True);p.setFont(font)
        moving=self.caption.startswith(('↑','↓'))
        p.setPen(Qt.NoPen)
        p.drawPixmap(3,3,glyph('badge',26))
        area=QRect(31,0,79,32)
        while font.pixelSize()>9 and p.fontMetrics().horizontalAdvance(self.caption)>area.width():
            font.setPixelSize(font.pixelSize()-1);p.setFont(font)
        color=('#90c6ff' if dark else '#2468d9') if moving else ('#e2edff' if dark else '#305586')
        if self.caption.startswith('↓'):color='#51e5b4' if dark else '#00805a'
        if '暂停' in self.caption:color='#ffc778' if dark else '#a65700'
        if '失败' in self.caption:color='#ff9191' if dark else '#c83448'
        p.setPen(QColor(color))
        p.drawText(area,Qt.AlignCenter,self.caption)
        p.end()
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.windowHandle().startSystemMove()
    def mouseDoubleClickEvent(self,e):self.w.showNormal();self.w.activateWindow()
    def contextMenuEvent(self,e):
        w=self.w;m=QMenu(self)
        m.addAction('打开主窗口',self.mouseOpen);m.addAction(w.pauseText(),w.pause)
        m.addSeparator();m.addAction('退出悬浮窗',w.toggleFloat);m.addAction('退出软件',w.quitApp);m.exec(e.globalPos())
    def mouseOpen(self):self.w.showNormal();self.w.activateWindow()
class Dismiss(QPushButton):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor('white' if self.underMouse() else '#899bb8' if self.window().cfg.get('dark') else '#536988'),1.6,Qt.SolidLine,Qt.RoundCap))
        p.translate(self.width()/2,self.height()/2)
        radius=4 if self.width()<25 else 5
        p.drawLine(-radius,-radius,radius,radius);p.drawLine(-radius,radius,radius,-radius)
        p.end()

class Caption(QLabel):
    def paintEvent(self,event):
        p=QPainter(self);p.setFont(self.font())
        p.setPen(self.palette().windowText().color())
        p.drawText(self.rect(),Qt.AlignVCenter|Qt.AlignLeft,self.fontMetrics().elidedText(self.text(),Qt.ElideRight,self.width()))
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.window().windowHandle().startSystemMove()

class Edge(QWidget):
    def __init__(self,parent,edge,cursor):
        super().__init__(parent);self.edge=edge;self.setCursor(cursor)
        self.setStyleSheet('background:transparent')
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.window().windowHandle().startSystemResize(self.edge)

class Window(QWidget):
    def __init__(self):
        super().__init__(None,Qt.Window|Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground);self.setWindowIcon(appIcon());self.setWindowTitle('轻链同步');self.resize(358,388);self.setMinimumSize(320,360);self.setMaximumWidth(530)
        DATA.mkdir(parents=True,exist_ok=True);self.path=DATA/'state.json'
        self.cfg=json.loads(self.path.read_text('utf8')) if self.path.exists() else {}
        self.files={};self.folders={};self.remoteDirs=set();self.parents={};self.links={};self.closedGroups=set();self.jobs=[];self.active=None;self.online=False;self.paused=False;self.seen={};self.retry={};self.cards={};self.dragGroup=''
        self.marker=QFrame(self);self.marker.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.marker.setStyleSheet('background:rgba(68,135,255,65);border:1px solid #548dff;border-radius:2px');self.marker.hide()
        self.order=[];self.rows={};self.compact=False;self.held={}
        self.metaTmp=tempfile.TemporaryDirectory();self.metaPath=Path(self.metaTmp.name)/META;self.metaBlocked=False
        self.tmp=tempfile.TemporaryDirectory();self.floating=Float(self)
        self.proc=QProcess(self);env=QProcessEnvironment.systemEnvironment()
        for k,v in dict(LANG='C.UTF-8',LC_ALL='C.UTF-8').items():env.insert(k,v)
        env.remove('RSYNC_PASSWORD');env.remove('RSYNC_PROXY')
        self.proc.setProcessEnvironment(env);self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.started.connect(self.checkPause)
        self.proc.readyReadStandardOutput.connect(self.read);self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(self.error)
        v=QVBoxLayout(self);v.setContentsMargins(14,9,14,13);v.setSpacing(8)
        self.caption=Caption('轻链同步');self.caption.setObjectName('caption')
        self.caption.setTextFormat(Qt.PlainText);self.caption.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.windowTitleChanged.connect(self.caption.setText)
        self.dismiss=Dismiss();self.dismiss.setObjectName('dismiss');self.dismiss.clicked.connect(self.hide);self.dismiss.setToolTip('隐藏到托盘');self.dismiss.setAccessibleName('隐藏到托盘')
        self.dismiss.setFixedSize(30,30);self.dismiss.setCursor(Qt.PointingHandCursor)
        self.badge=label('');self.badge.setPixmap(glyph('badge',20))
        self.header=row(self.badge,self.caption,self.dismiss);self.header.setStretch(1,1);v.addLayout(self.header)
        self.sun=button('',self.theme,'icon');self.settings=button('',self.options,'icon')
        self.search=QLineEdit();self.search.setObjectName('search');self.search.setFixedHeight(30);self.search.setClearButtonEnabled(True)
        self.search.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);self.search.hide()
        self.search.setPlaceholderText('搜索文件或文件夹');self.search.textChanged.connect(self.searchChanged)
        self.refreshBtn=button('',self.refresh,'icon');self.upBtn=button('',self.pick,'icon')
        self.newBtn=button('',self.editGroup,'icon')
        self.findBtn=button('',self.toggleSearch,'icon')
        self.filterBtn=button('',self.render,'filter');self.filterBtn.setCheckable(True)
        self.pauseBtn=button('',self.pause,'icon')
        self.searching=False
        for btn,kind,title in [(self.findBtn,'search','搜索文件或文件夹 (Ctrl+F)'),(self.refreshBtn,'refresh','刷新'),
                               (self.upBtn,'upload','上传文件'),(self.newBtn,'folder','新建本地文件夹'),
                               (self.filterBtn,'filter','只看已连接文件'),(self.pauseBtn,'pause','暂停同步'),
                               (self.sun,'sun','切换日夜模式'),(self.settings,'settings','设置')]:
            btn.setFixedSize(30,30);btn.setIconSize(QSize(18,18));btn.setToolTip(title);btn.setAccessibleName(title)
            btn.setIcon(QIcon(glyph(kind,18,'#5487ff')));btn.setCursor(Qt.PointingHandCursor)
        self.header.insertWidget(2,self.sun)
        self.header.setSpacing(5)
        self.bar=QWidget();self.toolsRow=QHBoxLayout(self.bar)
        self.toolsRow.setContentsMargins(0,0,0,0);self.toolsRow.setSpacing(0)
        self.toolsRow.addWidget(self.findBtn)
        self.toolsRow.addWidget(self.search,1)
        self.actionsRow=QWidget();controls=QHBoxLayout(self.actionsRow)
        controls.setContentsMargins(0,0,0,0);controls.setSpacing(5);controls.addStretch(1)
        for b in (self.refreshBtn,self.upBtn,self.newBtn,self.filterBtn,self.pauseBtn,self.settings):
            controls.addWidget(b)
        self.toolsRow.addWidget(self.actionsRow,1);v.addWidget(self.bar)
        self.placeTools(False)
        QShortcut(QKeySequence.Find,self,activated=lambda:self.toggleSearch(True))
        QShortcut(QKeySequence(Qt.Key_Escape),self,activated=lambda:self.toggleSearch(False))
        self.stack=QStackedWidget();v.addWidget(self.stack,1)
        login=QWidget();self.stack.addWidget(login);l=QVBoxLayout(login);l.setContentsMargins(12,0,12,0);l.setSpacing(6);l.addStretch()
        l.addLayout(row(label('连接文件服务器','hero'),None,label(VERSION,'muted')));l.addSpacing(6)
        self.host=QLineEdit(self.cfg.get('host',''));self.host.setPlaceholderText('IP 或域名')
        self.port=QLineEdit(self.cfg.get('port','873'));self.port.setValidator(QIntValidator(1,65535));self.port.setFixedWidth(80)
        self.user=QLineEdit();self.user.setPlaceholderText('账号')
        self.module=QLineEdit();self.module.setPlaceholderText('模块名')
        self.password=QLineEdit();self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText('登录后加密保存，下次自动登录')
        for field in (self.host,self.port,self.user,self.module,self.password):
            field.setFixedHeight(35);field.setStyleSheet('padding:0 10px;border-radius:11px')
            field.returnPressed.connect(self.login)
        def fieldBlock(title,field):
            box=QVBoxLayout();box.setSpacing(4);box.addWidget(label(title));box.addWidget(field)
            return box
        for left,right in [(('服务器地址',self.host),('端口',self.port)),(('账号',self.user),('模块名',self.module))]:
            pair=QHBoxLayout();pair.addLayout(fieldBlock(*left));pair.addLayout(fieldBlock(*right));l.addLayout(pair)
        l.addLayout(fieldBlock('密码',self.password));l.addSpacing(5)
        self.enter=button('登录并读取目录  →',self.login,'primary');l.addWidget(self.enter);l.addStretch(2)
        panel=QWidget();self.stack.addWidget(panel);p=QVBoxLayout(panel);p.setContentsMargins(0,0,0,0)
        p.setSpacing(0)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);p.addWidget(self.scroll)
        self.status=label('等待登录','muted')
        self.status.setMinimumWidth(0);self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        v.addWidget(self.status)
        self.exiting=False;self.tray=QSystemTrayIcon(self.windowIcon(),self)
        self.trayPopup=QMenu(self);self.trayPopup.aboutToShow.connect(self.trayMenu)
        self.tray.setContextMenu(self.trayPopup);self.tray.activated.connect(self.trayAction)
        self.tray.setToolTip('轻链同步 · 等待登录');self.tray.show();self.theme(False)
        self.floating.setVisible(self.cfg.get('float',False));self.timer=QTimer(self);self.timer.timeout.connect(self.scan);self.timer.start(1600)
        L,R,T,B=Qt.LeftEdge,Qt.RightEdge,Qt.TopEdge,Qt.BottomEdge
        self.edges=[Edge(self,edge,cursor) for edge,cursor in [
            (L,Qt.SizeHorCursor),(R,Qt.SizeHorCursor),(T,Qt.SizeVerCursor),(B,Qt.SizeVerCursor),
            (L|T,Qt.SizeFDiagCursor),(R|T,Qt.SizeBDiagCursor),(L|B,Qt.SizeBDiagCursor),(R|B,Qt.SizeFDiagCursor)]]
        self.loginPath=DATA/'login.dpapi'
        self.autoAttempt=False
        self.reconnect=QTimer(self);self.reconnect.setSingleShot(True)
        self.reconnect.timeout.connect(self.restoreLogin)
        for field in (self.host,self.port,self.user,self.module,self.password):
            field.textEdited.connect(self.reconnect.stop)
        if self.loginPath.is_file():self.reconnect.start(0)

    def restoreLogin(self):
        if self.online or self.active or not self.loginPath.is_file():return
        try:
            saved=json.loads(protectLogin(self.loginPath.read_bytes(),True))
            if not isinstance(saved,list) or len(saved)!=5 or not all(isinstance(v,str) and v for v in saved):
                raise ValueError()
        except (ValueError,OSError):
            self.info('无法读取登录信息，请重新登录');return
        for field,value in zip((self.host,self.port,self.user,self.module),saved):
            field.setText(value)
        self.login(saved[4])

    def rememberLogin(self):
        fields=[x.text().strip() for x in (self.host,self.port,self.user,self.module)]
        fields.append(self.proc.processEnvironment().value('RSYNC_PASSWORD'))
        try:
            content=protectLogin(json.dumps(fields,ensure_ascii=False).encode('utf8'))
            tmp=self.loginPath.with_suffix('.tmp')
            tmp.write_bytes(content);tmp.replace(self.loginPath)
        except OSError:
            QMessageBox.warning(self,'自动登录','登录成功，但无法加密保存登录信息。下次启动请重新登录。')

    def forgetLogin(self):
        self.reconnect.stop()
        try:self.loginPath.unlink(missing_ok=True)
        except OSError:
            QMessageBox.warning(self,'自动登录','无法清除保存的登录信息，请检查本机目录权限。')
            return False
        return True

    def placeTools(self,online):
        self.header.removeWidget(self.settings);self.actionsRow.layout().removeWidget(self.settings)
        if online:self.actionsRow.layout().addWidget(self.settings)
        else:self.header.insertWidget(self.header.count()-1,self.settings)
        self.settings.setVisible(True)
        self.bar.setVisible(online and not self.compact)
        self.toggleSearch(False)
    def searchChanged(self):
        self.render();self.scroll.verticalScrollBar().setValue(0)
    def toggleSearch(self,opened=None):
        if opened is None:opened=not self.searching
        if opened and (not self.online or self.compact):return
        self.searching=opened
        self.findBtn.setIcon(QIcon(glyph('back' if opened else 'search',18,'#5487ff')))
        tip='收起搜索 (Esc)' if opened else '搜索文件或文件夹 (Ctrl+F)'
        self.findBtn.setToolTip(tip);self.findBtn.setAccessibleName(tip)
        self.toolsRow.setSpacing(7 if opened else 0)
        self.actionsRow.setVisible(not opened)
        self.refreshBtn.setVisible(self.online and not self.compact and not opened)
        self.sun.setVisible(not self.compact and not opened)
        self.search.setVisible(opened)
        if opened:
            self.search.setFocus();self.search.selectAll()
        else:self.search.clear()
    def updatePause(self):
        self.pauseBtn.setIcon(QIcon(glyph('play' if self.paused else 'pause',18,'#16ad85' if self.paused else '#5487ff')))
        self.pauseBtn.setToolTip(self.pauseText());self.pauseBtn.setAccessibleName(self.pauseText())
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        dark=self.cfg.get('dark',False)
        p.setBrush(QColor('#131a28' if dark else '#f1f5ff'))
        p.setPen(QPen(QColor('#36435c' if dark else '#ccd9ef'),1))
        radius=9 if self.compact else 15
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),radius,radius)
    def compactAction(self,menu):
        action=menu.addAction('超精简模式')
        action.setCheckable(True);action.setChecked(self.cfg.get('compact',False))
        action.triggered.connect(self.setCompact)

    def setCompact(self,on):
        self.cfg['compact']=on;self.save()
        if self.online:self.applyMode(on)

    def applyMode(self,on):
        if self.compact==on:return
        if on:
            self.fullSize=self.size()
            self.filterBtn.setChecked(False);self.search.clear()
        self.compact=on
        self.toggleSearch(False)
        for widget in (self.refreshBtn,self.sun,self.bar,self.status):widget.setVisible(not on)
        self.badge.setVisible(not on)
        self.dismiss.setFixedSize(QSize(23,23) if on else QSize(30,30))
        self.caption.setStyleSheet('font-size:12px;font-weight:600;padding-left:5px' if on else '')
        self.header.setSpacing(3 if on else 5)
        login=self.stack.widget(0)
        policy=QSizePolicy.Ignored if on else QSizePolicy.Preferred
        login.setSizePolicy(policy,policy)
        self.layout().setContentsMargins(*((5,4,5,5) if on else (14,9,14,13)))
        self.layout().setSpacing(0 if on else 8)
        self.setMinimumSize(QSize(150,65) if on else QSize(320,360))
        self.setMaximumWidth(320 if on else 530)
        self.resize(QSize(184,100) if on else self.fullSize)
        self.render()
        self.layout().activate()
        if not on:
            area=self.screen().availableGeometry()
            self.move(max(area.left(),min(self.x(),area.right()-self.frameGeometry().width())),
                      max(area.top(),min(self.y(),area.bottom()-self.frameGeometry().height())))

    def toggleFile(self,key):
        if key not in self.links or (key in self.missing and key not in self.held):return self.menu(key)
        if key in self.held:
            self.held.pop(key);self.retry.pop(key,None)
            self.seen[key]=stamp(self.links[key][0])
            self.scan()
        else:
            self.held[key]=True
            self.jobs[:]=[j for j in self.jobs if not (j[:2]==('up',key) and j[3]=='watch')]
            if self.active and self.active[:2]==('up',key) and self.active[3]=='watch':
                self.interrupt()
        self.save();self.render()

    def removeLink(self,key):
        self.held.pop(key,None);self.links.pop(key,None)
        self.seen.pop(key,None);self.retry.pop(key,None)

    def trayAction(self,reason):
        if reason in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick):self.restore()
    def restore(self):
        self.showNormal();self.raise_();self.activateWindow()
    def trayMenu(self):
        m=self.trayPopup;m.clear()
        m.addAction('打开轻链同步',self.restore)
        m.addAction(self.pauseText(),self.pause)
        self.compactAction(m)
        m.addAction('关闭悬浮窗' if self.floating.isVisible() else '开启悬浮窗',self.toggleFloat)
        m.addSeparator();m.addAction('退出软件',self.quitApp)
    def quitApp(self):
        self.exiting=True;self.close();QApplication.quit()

    def save(self):
        tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(self.cfg,ensure_ascii=False),'utf8');tmp.replace(self.path)
    def theme(self,flip=True):
        d=self.cfg.get('dark',False)^flip;self.cfg['dark']=d;self.sun.setIcon(QIcon(glyph('moon' if d else 'sun',20,'#bfd4ff' if d else '#f59b33')))
        self.settings.setIcon(QIcon(glyph('settings',20,'#bed0f6' if d else '#526686')))
        self.floating.update();self.update()
        bg,card,ink,muted,border,hover=('#131a28','#202b3e','#eef4ff','#a4b4ce','#324058','#2b4164') if d else ('#f1f5ff','#ffffff','#172c48','#647994','#e6ecfb','#e3efff')
        QApplication.instance().setStyleSheet(f"""
        QWidget{{background:{bg};color:{ink};font:10pt 'Microsoft YaHei UI'}}
        QLabel{{background:transparent}} #title{{font-size:18px;font-weight:bold}} #hero{{font-size:24px;font-weight:bold}}
        #muted{{color:{muted};font-size:12px}} #logo,#bubble,#primary{{background:#5277f8;color:white;border-radius:16px;padding:7px 12px;font-weight:bold}}
        QPushButton#icon,QPushButton#filter{{background:transparent;border:none;padding:0;border-radius:9px}}
        QPushButton#icon:hover,QPushButton#filter:hover{{background:{hover}}}
         #caption{{font-size:15px;font-weight:bold}}
        #dismiss{{font:20px 'Segoe UI';border:0;padding:0;background:transparent;color:{muted};border-radius:10px}}
        #dismiss:hover{{background:#ed5364;color:white}}
        #search{{font-size:12px;padding:0 10px;border-radius:15px}}
        QPushButton#group{{background:transparent;border:0;border-radius:8px;color:{'#aebad0' if d else '#596a81'};text-align:left;font-weight:600}}
        QPushButton#group:hover{{background:{hover};color:{'#92bcff' if d else '#3068dc'}}}
        QFrame#card{{background:transparent;border:none;border-radius:10px}}
        QFrame#card:hover{{background:{'#202a3b' if d else '#e2ebfb'}}} #primary{{padding:7px 10px}}
        QPushButton,QToolButton,QLineEdit,QComboBox,QTabBar::tab{{background:{card};border:1px solid {border};border-radius:15px;padding:6px 10px}}
        QLineEdit{{padding:11px 14px;selection-background-color:#5277f8}} QLineEdit:focus{{border-color:#448afe}}
        QPushButton:hover,QMenu::item:selected,QTabBar::tab:selected{{background:{hover};color:#3985ff}}
        #primary:hover{{background:#1657d4;color:white}} QPushButton:disabled{{color:{muted}}}
        QMenu,QAbstractItemView{{background:{card};border:1px solid {border};border-radius:16px}}
        #card QLabel,#card QPushButton{{background:transparent;border:none;padding:0}}
        #bubble{{background:{'#24385b' if d else '#5277f8'};color:white}}
        QMenu::item{{padding:9px 20px}} QScrollArea{{border:none}} QScrollBar:vertical{{width:6px;background:transparent}}
        QScrollBar::handle:vertical{{background:{muted};border-radius:3px;min-height:25px}}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0}}
        """)
        if flip:self.save()
    def toggleFloat(self):
        self.cfg['float']=not self.floating.isVisible();self.floating.setVisible(self.cfg['float']);self.save()
    def options(self):
        m=QMenu(self);a=m.addAction('开启悬浮窗',self.toggleFloat);a.setCheckable(True);a.setChecked(self.floating.isVisible())
        self.compactAction(m)
        key=r'Software\Microsoft\Windows\CurrentVersion\Run'
        def startup(on):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key) as h:
                if on:winreg.SetValueEx(h,'LightRsyncFiles',0,winreg.REG_SZ,'"'+sys.executable+'"')
                else:winreg.DeleteValue(h,'LightRsyncFiles')
        b=m.addAction('开机自动启动');b.setCheckable(True)
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as h:winreg.QueryValueEx(h,'LightRsyncFiles');b.setChecked(True)
        except OSError:pass
        b.triggered.connect(startup)
        if self.online:
            a=m.addAction('退出登录 / 切换账号',self.logout);a.setEnabled(not self.jobs and not self.active)
        elif self.loginPath.is_file():
            a=m.addAction('清除自动登录信息',self.logout);a.setEnabled(not self.jobs and not self.active)
        m.exec(QCursor.pos())
    def logout(self):
        if not self.forgetLogin():return
        self.paused=False;self.updatePause()
        self.applyMode(False);self.seen.clear()
        self.module.clear();self.password.clear();self.sessionPassword()
        self.online=False;self.setAcceptDrops(False);self.stack.setCurrentIndex(0);self.search.clear();self.filterBtn.setChecked(False);self.setWindowTitle('轻链同步');self.placeTools(False);self.caption.setToolTip('');self.closedGroups.clear();self.user.clear();self.links={};self.files={};self.folders={};self.remoteDirs=set();self.parents={};self.retry.clear();self.info('等待登录')
    def info(self,t,s=''):
        self.status.setStyleSheet('')
        self.status.setText(self.status.fontMetrics().elidedText(t,Qt.ElideRight,max(128,self.status.width()-3)))
        self.status.setToolTip(t);self.floating.setText(s or t);self.tray.setToolTip('轻链同步 · '+t)
    def resizeEvent(self,e):
        super().resizeEvent(e)
        w,h=self.width(),self.height()
        for grip,rect in zip(getattr(self,'edges',[]),[
            (0,9,4,h-18),(w-4,9,4,h-18),(9,0,w-18,4),(9,h-4,w-18,4),
            (0,0,9,9),(w-9,0,9,9),(0,h-9,9,9),(w-9,h-9,9,9)]):
            grip.setGeometry(*rect);grip.raise_()
        if getattr(self,'compact',False) and e.oldSize().width()!=e.size().width():self.render()
        if hasattr(self,'status') and self.status.toolTip():
            self.status.setText(self.status.fontMetrics().elidedText(self.status.toolTip(),Qt.ElideRight,max(128,self.status.width()-3)))
    def sessionPassword(self,value=None):
        env=self.proc.processEnvironment()
        if value is None:env.remove('RSYNC_PASSWORD')
        else:env.insert('RSYNC_PASSWORD',value)
        self.proc.setProcessEnvironment(env)
    def login(self,savedPassword=None):
        if not self.enter.isEnabled() or self.online:return
        h,p,u,m=[x.text().strip() for x in (self.host,self.port,self.user,self.module)]
        if not re.fullmatch(r'[\w.-]+',h) or not p.isdigit() or not 0<int(p)<65536:return self.info('请检查服务器地址和端口')
        if not re.fullmatch(r'[\w.-]+',u) or not valid(u):return self.info('请检查账号')
        if not re.fullmatch(r'[\w. -]+',m) or m in ('.','..'):return self.info('请检查模块名')
        self.autoAttempt=savedPassword is not None
        password=savedPassword if self.autoAttempt else self.password.text()
        if not password:return self.info('请输入密码')
        self.reconnect.stop()
        self.sessionPassword(password);self.password.clear()
        self.cfg.update(host=h,port=p);self.url=f'rsync://{u}@{h}:{p}/{m}/'
        self.stack.widget(0).setEnabled(False);self.enter.setEnabled(False);self.enqueue('login')
    def refresh(self):self.enqueue('list')
    def enqueue(self,op,k='',p='',link=False):
        j=(op,k,p,link)
        if j!=self.active and j not in self.jobs:self.jobs.append(j)
        self.pump()
    def pump(self):
        if self.paused and not self.active:
            for i,job in enumerate(self.jobs):
                if job[0]=='pushLayout':
                    self.jobs.insert(0,self.jobs.pop(i));break
        if self.active or not self.jobs or (self.paused and self.jobs[0][0]!='pushLayout'):
            if self.paused and self.online:self.render()
            return
        self.active=self.jobs.pop(0);op,k,p,link=self.active;self.raw=b'';self.interrupted=False
        if k.casefold()==META.casefold():
            self.active=None;QTimer.singleShot(0,self.pump);return
        args=['--contimeout=12','--timeout=60'];remote=self.url+k
        self.before=stamp(p);self.info('正在读取目录…')
        if op in ('list','login','check'):args+=['-r','--list-only','--no-human-readable',self.url]
        elif op=='pullLayout':
            self.info('读取分组');self.metaPath.unlink(missing_ok=True)
            args+=['--ignore-times','--max-size=16m',self.url+META,unix(self.metaPath)]
        elif op=='pushLayout':
            self.info('保存分组')
            self.sentLayout=self.layoutBytes()
            self.metaPath.write_bytes(self.sentLayout)
            args+=['--ignore-times',unix(self.metaPath),self.url+META]
        elif op=='verify':
            # Compare content only. Require an explicit unchanged regular-file record.
            args+=['-ncii','--out-format=CHECK:%i',remote,unix(p)]
            self.info('核对内容');self.render()
        elif op=='del':args+=['--delete-missing-args',unix(self.tmp.name)+'/'+k.split('/')[-1],self.url+k.rpartition('/')[0]+('/' if '/' in k else '')];self.info('删除服务器文件…')
        elif op in ('up','down'):
            args+=['-t','--partial-dir=.light-rsync-partial','--progress','--no-whole-file','--ignore-times']
            args+=([unix(p),remote] if op=='up' else [remote,unix(p)])
            self.total=(self.before or [0,0])[1] if op=='up' else self.files.get(k,(0,''))[0]
            self.render();self.progress('0 B','0 B/s')
        else:raise ValueError('未知操作')
        self.proc.start(str(BIN/'rsync.exe'),args)
    def progress(self,n,s):
        op,k,*_=self.active;verb='↑ 上传' if op=='up' else '↓ 下载'
        t=f'{verb}  {n} / {size(self.total)}  {s}';self.info(t,verb+'   '+s)
        color='#398aff' if op=='up' else '#12a47d'
        self.status.setStyleSheet(f'color:{color}')
        if k in self.cards:
            self.cards[k].setText(t);self.cards[k].setStyleSheet(f'font-size:11px;color:{color}')
    def read(self):
        self.raw+=bytes(self.proc.readAllStandardOutput())
        if self.active and (self.active[0] in ('up','down')):
            matches=re.findall(rb'\r\s*([\d,]+B?)\s+\d+%\s+(\S+/s)',self.raw[-512:])
            if matches:self.progress(size(int(matches[-1][0].rstrip(b'B').replace(b',',b''))),matches[-1][1].decode())
    def error(self,e):
        if e==QProcess.FailedToStart:self.raw=b'rsync.exe unavailable';self.done(1)
    def done(self,code,*_):
        self.read();op,k,p,link=self.active;raw=self.raw.decode('utf8','replace')
        changed=False
        if self.interrupted and code:
            if not (link=='watch' and k in self.held):self.jobs.insert(0,self.active)
        elif code:
            autoFailure=op=='login' and self.autoAttempt
            if op=='login':self.sessionPassword()
            if op=='pullLayout':
                self.metaBlocked=True;self.connected()
            if op in ('pullLayout','pushLayout'):raw='.rsynclink 配置同步失败，已保留本机分组。\n'+raw
            self.retry[k]=time.time()+60;self.info('操作失败 · '+raw[:100])
            if autoFailure and 'auth failed' in raw.lower():
                self.forgetLogin();self.info('密码已失效，请重新登录');self.password.setFocus()
            elif autoFailure and (code in (10,12,30,35) or 'connection refused' in raw.lower()):
                self.info('连接失败，30 秒后重试');self.reconnect.start(30000)
            else:QMessageBox.warning(self,'同步失败',raw[-900:] or '请检查网络和权限')
        elif op in ('list','login','check'):
            self.files,self.remoteDirs=parse(raw)
            meta=self.files.pop(META,None)
            collisions=[k for k in self.files if k.casefold()==META]
            for k in collisions:self.files.pop(k,None)
            if op=='login':
                if not self.autoAttempt:self.rememberLogin()
                self.order=self.cfg.setdefault('order',{}).setdefault(self.url,[])
                self.copies=self.cfg.setdefault('copies',{}).setdefault(self.url,{})
                self.held=self.cfg.setdefault('pausedFiles',{}).setdefault(self.url,{})
                self.links=self.cfg.setdefault('links',{}).setdefault(self.url,{})
                for name in list(self.links):
                    if name.casefold()==META:self.links.pop(name)
                self.loadGroups()
                self.metaBlocked=False
                if collisions or any(x.casefold()==META for x in self.remoteDirs) or (meta and meta[0]>16*1024*1024):
                    self.metaBlocked=True;self.connected()
                    QMessageBox.warning(self,'分组配置','.rsynclink 路径冲突或文件过大，本次仅使用本机分组。')
                elif self.cfg.get('pendingLayout',{}).get(self.url):
                    self.connected();changed=True
                elif meta:self.jobs.insert(0,('pullLayout','','',False))
                else:self.connected();changed=True
            if op=='check':self.compare(k,p,folder=link)
        elif op=='pullLayout':
            try:self.readLayout()
            except (ValueError,TypeError,KeyError,OSError,RecursionError):
                self.metaBlocked=True
                QMessageBox.warning(self,'分组配置','.rsynclink 无法解析。保留原文件，本次仅使用本机分组。')
            self.connected()
        elif op=='pushLayout':
            if not any(j[0]=='pushLayout' for j in self.jobs) and self.layoutBytes()==self.sentLayout:
                self.cfg.setdefault('pendingLayout',{}).pop(self.url,None)
        elif op=='verify':
            if not self.before or stamp(p)!=self.before:
                if stamp(p):self.jobs.insert(0,('check',k,p,link))
            elif any(line.rstrip()=='CHECK:.f' for line in raw.splitlines()):
                self.links[k]=[p,self.before];self.retry.pop(k,None)
                if link in self.folders:self.parents[k]=link;changed=True
            else:self.compare(k,p,verified=True,folder=link)
        elif op=='del':changed=True;self.parents.pop(k,None);self.files.pop(k,None);self.removeLink(k);self.copies.pop(k,None)
        else:
            sig=self.before if op=='up' else stamp(p)
            if op=='down' and sig:self.copies[k]=p
            if link and sig:
                self.links[k]=[p,sig]
                if op=='up' and link in self.folders:self.parents[k]=link;changed=True
            elif op=='down' and not link:self.removeLink(k)
            if op=='up' and sig and k not in self.files:changed=True
            if op=='up' and sig:self.files[k]=(sig[1],datetime.fromtimestamp(sig[0]/1e9).strftime('%Y/%m/%d %H:%M:%S'))
            self.retry.pop(k,None)
        self.stack.widget(0).setEnabled(True)
        self.enter.setEnabled(not any(j[0]=='pullLayout' for j in self.jobs));self.active=None;self.render();self.save()
        if changed:self.syncLayout()
        if self.paused:self.info('已暂停')
        elif not code and not self.active:self.info(f'空闲   ·   {len(self.files)} 个文件')
        QTimer.singleShot(0,self.pump)
    def pauseText(self):return '继续同步' if self.paused else '暂停'
    def checkPause(self):
        if not self.active:return
        op,key,_,kind=self.active
        if (self.paused and op in ('up','down')) or (kind=='watch' and key in self.held):self.interrupt()
    def interrupt(self):
        if self.active and self.proc.state()==QProcess.Running:
            self.interrupted=True
            subprocess.run([str(BIN/'kill.exe'),'-W','-INT',str(self.proc.processId())],creationflags=subprocess.CREATE_NO_WINDOW)
    def pause(self):
        self.paused=not self.paused;self.updatePause()
        if self.paused:
            self.info('已暂停');self.render()
            if self.active and (self.active[0] in ('up','down')):self.interrupt()
        else:
            self.info('正在扫描链接…');self.retry.clear();self.scan();self.pump()
            if not self.active:self.info('空闲')
    def scan(self):
        if not self.online or self.paused or self.active:return
        for k,(p,old) in list(self.links.items()):
            sig=stamp(p)
            if k not in self.held and sig and sig!=old and self.seen.get(k)==sig and time.time()>self.retry.get(k,0) and not self.busy(k):
                self.enqueue('up',k,p,'watch')
            self.seen[k]=sig
        if not self.active and {k for k in self.links if not self.seen.get(k)}!=getattr(self,'missing',set()):self.render()
    def busy(self,k):return any(j and j[1]==k for j in [self.active,*self.jobs])
    def closeEvent(self,e):
        if not self.exiting and self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            e.ignore();self.hide();return
        self.tray.hide()
        if self.active and self.proc.state()!=QProcess.NotRunning:
            self.proc.finished.disconnect();self.interrupt()
            if not self.proc.waitForFinished(3000):self.proc.kill();self.proc.waitForFinished()
        self.floating.close();self.save();e.accept()
    def pick(self):
        files,_=QFileDialog.getOpenFileNames(self,'选择文件')
        if files:self.upload(files)
    def readLayout(self):
        if self.metaPath.stat().st_size>16*1024*1024:raise ValueError('配置过大')
        data=json.loads(self.metaPath.read_text('utf-8-sig'))
        if data['version']!=1:raise ValueError('配置版本不支持')
        names,parents,order=data['names'],data['parents'],data['order']
        if not isinstance(names,dict) or not isinstance(parents,dict) or not isinstance(order,list):raise ValueError()
        if not all(k.startswith(':') and isinstance(name,str) and valid(name) for k,name in names.items()):raise ValueError()
        for k in [*parents,*order]:
            if not isinstance(k,str) or (k not in names and not all(map(valid,k.split('/')))):raise ValueError()
            seen=set()
            while k in parents and parents[k]!='':
                k=parents[k]
                if k in seen or k not in names or len(seen)>=100:raise ValueError('文件夹层级无效')
                seen.add(k)
        self.folders.clear();self.folders.update(names)
        self.parents.clear();self.parents.update(parents)
        self.order[:]=order

    def layoutBytes(self):
        known=set(self.files)|set(self.folders)
        data=dict(version=1,names=self.folders,parents={k:v for k,v in self.parents.items() if k in known and v in self.folders},
                  order=[k for k in self.order if k in known])
        return json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2).encode('utf8')

    def syncLayout(self):
        if not self.online or self.metaBlocked:return
        self.cfg.setdefault('pendingLayout',{})[self.url]=True
        self.save()
        if not any(j[0]=='pushLayout' for j in self.jobs):
            self.jobs.append(('pushLayout','','',False))
        self.pump()

    def connected(self):
        self.online=True;self.setAcceptDrops(True);self.stack.setCurrentIndex(1)
        self.placeTools(True)
        self.setWindowTitle('轻链同步-'+self.user.text().strip())
        self.caption.setToolTip(self.windowTitle()+' @ '+self.host.text()+' / '+self.module.text())
        self.applyMode(self.cfg.get('compact',False))
        self.render()

    def loadGroups(self):
        views=self.cfg.setdefault('localGroups',{})
        if self.url not in views:
            # Import previous remote directory names once, without touching remote paths.
            names={':'+d:d.split('/')[-1] for d in sorted(self.remoteDirs)}
            parents={}
            for k in set(self.files)|set(self.links)|self.remoteDirs:
                parent=k.rpartition('/')[0]
                if parent in self.remoteDirs:
                    parents[(':' if k in self.remoteDirs else '')+k]=':'+parent
            self.order[:]=[':'+k if k in self.remoteDirs else k for k in self.order]
            views[self.url]={'names':names,'parents':parents}
        view=views[self.url]
        self.folders=view['names'];self.parents=view['parents']

    def ancestors(self,key):
        while self.parents.get(key) in self.folders:
            key=self.parents[key]
            yield key

    def editGroup(self,key=''):
        name,ok=QInputDialog.getText(self,'重命名文件夹' if key else '新建本地文件夹','文件夹名称',text=self.folders.get(key,''))
        if ok:self.setGroup(name.strip(),key)

    def setGroup(self,name,key=''):
        if not valid(name) or any(other!=key and self.parents.get(other,'')==self.parents.get(key,'') and title.casefold()==name.casefold() for other,title in self.folders.items()):
            return QMessageBox.warning(self,'文件夹','名称无效或存在同名文件夹')
        if not key:
            key=':'+str(time.time_ns());self.order.append(key)
            self.filterBtn.setChecked(False);self.search.clear()
        self.folders[key]=name;self.save();self.render();self.syncLayout()
        return key

    def groupChoice(self,key):
        box=QMessageBox(self);box.setWindowTitle('删除本地文件夹')
        box.setTextFormat(Qt.PlainText)
        box.setText(f'删除「{self.folders[key]}」时，是否同时删除内容？')
        box.setInformativeText('是：删除组内的服务器文件，保留电脑上的文件。\n否：保留内容，移至上一级末尾。')
        yes=box.addButton('是',QMessageBox.DestructiveRole)
        no=box.addButton('否',QMessageBox.AcceptRole)
        box.addButton('取消',QMessageBox.RejectRole);box.setDefaultButton(no);box.exec()
        return True if box.clickedButton()==yes else False if box.clickedButton()==no else None

    def deleteGroup(self,key):
        if key not in self.folders:return
        delete=self.groupChoice(key)
        if delete is None:return
        parent=self.parents.get(key,'')
        if delete:
            if any(j and j[0]!='pushLayout' for j in (self.active,*self.jobs)) or self.paused:
                return QMessageBox.information(self,'删除内容','请在同步空闲且未暂停时操作。')
            members=[k for k in self.order if key in self.ancestors(k)]
            files=[k for k in members if k not in self.folders]
            if files and not self.ask(f'确认删除 {len(files)} 个服务器文件并解除相关链接？\n本地文件保留，远端删除不可撤销。\n'+'\n'.join(files[:6])):return
            for k in files:
                if k in self.files:self.jobs.append(('del',k,'',False))
                else:self.removeLink(k)
            remove={key}|set(members)
        else:
            children=[k for k in self.order if self.parents.get(k)==key]
            for child in children:
                self.parents[child]=parent
                self.order.remove(child);self.order.append(child)
            remove={key}
        for k in remove:
            self.folders.pop(k,None);self.parents.pop(k,None);self.closedGroups.discard(k)
            if k in self.order:self.order.remove(k)
        for k,group in list(self.parents.items()):
            if group in remove:self.parents.pop(k)
        self.save();self.render();self.syncLayout();self.pump()

    def folderMenu(self,k):
        m=QMenu(self)
        m.addAction('重命名文件夹',lambda:self.editGroup(k))
        m.addAction('删除文件夹',lambda:self.deleteGroup(k))
        m.exec(QCursor.pos())

    def eventFilter(self,obj,event):
        if event.type()==QEvent.MouseButtonPress and event.button()==Qt.LeftButton:
            self.origin=event.globalPosition().toPoint()
        if event.type()==QEvent.MouseMove and event.buttons() & Qt.LeftButton and getattr(self,'origin',None) is not None:
            if (event.globalPosition().toPoint()-self.origin).manhattanLength()>=QApplication.startDragDistance():
                self.origin=None
                if isinstance(obj,QPushButton):obj.setDown(False)
                drag=QDrag(self);data=QMimeData();data.setData('application/x-light-key',obj.property('entry').encode())
                drag.setMimeData(data);drag.setPixmap(obj.grab().scaledToHeight(24,Qt.SmoothTransformation))
                drag.exec(Qt.MoveAction);self.marker.hide();return True
        return super().eventFilter(obj,event)

    def bindDrag(self,obj,key):
        obj.setProperty('entry',key);obj.installEventFilter(self)
    def hit(self,e):
        pos=e.position().toPoint()
        if not self.scroll.geometry().contains(self.scroll.parentWidget().mapFrom(self,pos)):return '','outside'
        for key,item in self.rows.items():
            y=item.mapTo(self,QPoint()).y();dy=pos.y()-y
            if -4<=dy<item.height()+5:
                into=key in self.folders and 0.23<dy/item.height()<0.77
                return key,('into' if into else 'before' if dy<item.height()/2 else 'after')
        return '','into'
    def dragEnterEvent(self,e):
        if e.source() is self or any(u.isLocalFile() for u in e.mimeData().urls()):e.acceptProposedAction()
    def dragMoveEvent(self,e):
        if e.source() is not self:return e.acceptProposedAction()
        pt=self.scroll.viewport().mapFrom(self,e.position().toPoint())
        bar=self.scroll.verticalScrollBar()
        if pt.y()<20:bar.setValue(bar.value()-12)
        if pt.y()>self.scroll.viewport().height()-20:bar.setValue(bar.value()+12)
        key,mode=self.hit(e)
        if key:
            item=self.rows[key];pt=item.mapTo(self,QPoint())
            self.marker.setGeometry(pt.x(),pt.y()+(item.height() if mode=='after' else 0),item.width(),item.height() if mode=='into' else 3)
            self.marker.raise_();self.marker.show()
        else:self.marker.hide()
        e.acceptProposedAction()
    def dragLeaveEvent(self,e):self.marker.hide()
    def dropEvent(self,e):
        key,mode=self.hit(e);self.marker.hide()
        if e.source() is self:
            src=bytes(e.mimeData().data('application/x-light-key')).decode()
            e.acceptProposedAction()
            QTimer.singleShot(0,lambda:self.place(src,key,mode));return
        files=[u.toLocalFile() for u in e.mimeData().urls() if os.path.isfile(u.toLocalFile())]
        if files:e.acceptProposedAction();self.upload(files,key if key in self.folders else '')
    def place(self,src,key,mode):
        if src==key or not self.online or mode=='outside' or src not in self.order:return
        if key and key not in self.order:return
        parent=key if mode=='into' else self.parents.get(key,'')
        if parent==src or src in self.ancestors(parent):return
        if src in self.folders and parent:
            levels={src:1}
            for child in self.folders:
                chain=list(self.ancestors(child))
                if src in chain:levels[child]=chain.index(src)+2
            if max(levels.values())+1+len(list(self.ancestors(parent)))>100:return self.info('文件夹层级过深')
        if src in self.folders and any(k!=src and self.parents.get(k,'')==parent and name.casefold()==self.folders[src].casefold() for k,name in self.folders.items()):
            return self.info('已有同名文件夹')
        self.parents[src]=parent;self.closedGroups.discard(parent)
        self.order.remove(src)
        if mode=='into':self.order.append(src)
        else:self.order.insert(self.order.index(key)+int(mode=='after'),src)
        self.save();self.render();self.syncLayout()
    def upload(self,files,folder=''):
        for p in files:
            k=Path(p).name
            if k.casefold()==META.casefold():
                QMessageBox.warning(self,'无法上传','.rsynclink 是分组配置文件，请换一个文件名。');continue
            self.enqueue('check',k,p,folder)
    def compare(self,k,p,verified=False,folder=''):
        sig=stamp(p)
        if not sig:return
        if not verified and k in self.files and self.files[k][0]==sig[1]:
            self.jobs.insert(0,('verify',k,p,folder));return
        if any(os.path.normcase(v[0])==os.path.normcase(p) and other!=k for other,v in self.links.items()):
            if not self.ask('本地文件已链接其他服务器路径，是否额外建立链接？'):return
        if k in self.remoteDirs:return QMessageBox.warning(self,'无法上传','存在同名文件夹')
        if k in self.files:
            n,t=self.files[k];local=datetime.fromtimestamp(sig[0]/1e9).strftime('%Y/%m/%d %H:%M:%S')
            newer='本地较新' if local>t else '服务器较新' if local<t else '时间相同'
            box=QMessageBox(self);box.setWindowTitle('同名文件 · '+newer);box.setTextFormat(Qt.PlainText)
            box.setText(f'{k}\n\n本地　{local}   {size(sig[1])}\n远端　{t}   {size(n)}\n\n{newer}，请选择要保留的版本。')
            a=box.addButton('保留本地并覆盖',QMessageBox.DestructiveRole);b=box.addButton('保留服务器',QMessageBox.ActionRole);box.addButton('取消',QMessageBox.RejectRole);box.exec()
            if box.clickedButton()==b:
                if self.ask('下载服务器版本？'):self.download(k,p)
                return
            if box.clickedButton()!=a:return
        self.jobs.insert(0,('up',k,p,folder or True))
    def ask(self,t):return QMessageBox.question(self,'轻链同步',t,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    def openFile(self,k):
        path=self.links.get(k,[None])[0]
        if not stamp(path or ''):path=self.copies.get(k)
        if path and stamp(path):
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
                QMessageBox.warning(self,'无法打开文件','请检查文件关联或访问权限。')
        elif k in self.files:self.download(k)
        else:self.menu(k)
    def download(self,k,default=''):
        if self.busy(k) and not (self.active and self.active[0] in ('check','verify')):return
        p,_=QFileDialog.getSaveFileName(self,'保存服务器文件',default or k.split('/')[-1])
        if not p:return
        link=self.ask('是否建立链接？\n是：本地修改将自动上传。\n否：仅下载，成功后停止此文件原有的同步。')
        if any(os.path.normcase(v[0])==os.path.normcase(p) and other!=k for other,v in self.links.items()):
            return QMessageBox.warning(self,'文件已链接','该路径已链接到另一个服务器文件，请选择其他保存位置。')
        if self.active and self.active[0] in ('check','verify'):self.jobs.insert(0,('down',k,p,link))
        else:self.enqueue('down',k,p,link)
    def unlink(self,k):
        if not self.busy(k):self.removeLink(k);self.save();self.render()
    def menu(self,k):
        m=QMenu(self)
        if k in self.files and not self.busy(k):
            m.addAction('下载文件',lambda:self.download(k))
            m.addAction('删除服务器文件',lambda:self.ask('仅删除服务器上的 '+k+'？本地文件将保留。') and self.enqueue('del',k))
        if k in self.links:
            p=self.links[k][0];m.addAction('打开本地目录',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(p).parent))))
            m.addAction('继续同步此文件' if k in self.held else '暂停同步此文件',lambda:self.toggleFile(k))
            if not self.busy(k):m.addAction('解除链接',lambda:self.unlink(k))
        if self.compact:self.compactAction(m)
        m.exec(QCursor.pos())
    def fold(self,k):
        self.closedGroups.symmetric_difference_update({k});self.render()
    def render(self,*_):
        if not self.online:return
        self.filterBtn.setToolTip(('显示全部文件' if self.filterBtn.isChecked() else '只看已连接文件')+f' · 已连接 {len(self.links)}')
        self.filterBtn.setIcon(QIcon(glyph('filtered' if self.filterBtn.isChecked() else 'filter',18,'#5487ff')))
        self.missing={k for k,(path,_) in self.links.items() if not stamp(path)}
        y=self.scroll.verticalScrollBar().value();w=QWidget();v=QVBoxLayout(w);v.setContentsMargins(0,4,5,4);v.setAlignment(Qt.AlignTop);v.setSpacing(3);self.cards={}
        mini=self.compact
        if mini:
            v.setContentsMargins(0,0,0,0);v.setSpacing(2)
            w.setContextMenuPolicy(Qt.CustomContextMenu);w.customContextMenuRequested.connect(lambda _:self.options())
        keys=set(self.links if self.filterBtn.isChecked() else self.files)
        pending={j[1]:j[0] for j in self.jobs if j[0] in ('up','down','check')}
        if not self.filterBtn.isChecked():
            keys.update(pending)
            if self.active and self.active[0]=='up':keys.add(self.active[1])
        q=self.search.text().strip().casefold();groups={};self.rows={}
        matched={d for d,name in self.folders.items() if q in name.casefold()}
        visible={k for k in keys if q in k.casefold() or any(d in matched for d in self.ancestors(k))}
        dirs=set() if self.filterBtn.isChecked() else matched
        for k in visible|dirs:dirs.update(self.ancestors(k))
        known=set(self.files)|set(self.folders)|set(self.links)
        self.order[:]=list(dict.fromkeys(k for k in self.order if k in known))
        self.order.extend(sorted(known-set(self.order),key=lambda k:(k in self.folders,k.casefold())))
        for k in self.order+sorted((visible|dirs)-known):
            if k in visible or k in dirs:groups.setdefault(self.parents.get(k,''),[]).append(k)
        if not groups:v.addWidget(label('未找到匹配的文件或文件夹' if q else '拖入文件上传' if mini else '暂无文件  ·  拖入文件即可上传并链接','muted'))
        def layout(parent,depth):
            for k in groups.get(parent,[]):
                indent=min(depth*12,36)
                if k in dirs:
                    g=k;collapsed=g in self.closedGroups and not q
                    name=self.fontMetrics().elidedText(self.folders[g],Qt.ElideMiddle,210)
                    b=button(('▸  ' if collapsed else '▾  ')+name+f'   ({len(groups.get(g,[]))})',lambda g=g:self.fold(g))
                    b.setObjectName('group');b.setCursor(Qt.PointingHandCursor)
                    b.setStyleSheet(f'padding-left:{10+indent}px')
                    if mini:
                        b.setFixedHeight(23);b.setMinimumWidth(0);b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
                        b.setStyleSheet(f'font-size:12px;padding:0 0 0 {5+indent}px')
                        b.setText(('▸  ' if collapsed else '▾  ')+b.fontMetrics().elidedText(self.folders[g],Qt.ElideMiddle,self.width()-50-indent))
                    b.setToolTip(self.folders[g]+' · 拖到中间移入，拖到边缘排序，右键管理')
                    b.setContextMenuPolicy(Qt.CustomContextMenu);b.customContextMenuRequested.connect(lambda _,g=g:self.folderMenu(g))
                    self.bindDrag(b,g);self.rows[g]=b;v.addWidget(b)
                    if not collapsed:layout(g,depth+1)
                    continue
                f=QFrame();f.setObjectName('card');f.setAttribute(Qt.WA_Hover);h=QHBoxLayout(f);h.setContentsMargins(10+indent,9,10,9);h.setSpacing(11)
                name=k.split('/')[-1];suffix=Path(name).suffix[1:].upper()[:4] or 'FILE'
                tint=('#4b8bff' if suffix in ('DOC','DOCX','TXT','MD') else '#29b69b' if suffix in ('XLS','XLSX','CSV') else '#ef8173' if suffix in ('PDF','PPT','PPTX') else '#9276f9')
                icon=button(suffix,lambda k=k:self.openFile(k),'formatIcon')
                icon.setCursor(Qt.PointingHandCursor);icon.setFixedSize(QSize(32,23) if mini else QSize(44,44))
                icon.setToolTip(('打开本地文件' if (k in self.links and k not in self.missing) or (k in self.copies and stamp(self.copies[k])) else '下载文件')+' · '+name)
                icon.setAccessibleName(icon.toolTip())
                icon.setStyleSheet(f"""
                    QPushButton#formatIcon{{color:{tint};font:bold {10 if mini else 12}px "Segoe UI";background:#22{tint[1:]};border:none;padding:0;border-radius:{7 if mini else 13}px}}
                    QPushButton#formatIcon:hover{{color:white;background:qlineargradient(x1:0,y1:0,x2:0.6,y2:1,stop:0 #70d9ff,stop:1 #4261ef)}}
                """)
                h.addWidget(icon);c=QVBoxLayout();c.setSpacing(4)
                title=label(self.fontMetrics().elidedText(name,Qt.ElideMiddle,self.width()-185-indent),'filename')
                title.setStyleSheet('font-weight:bold');title.setToolTip(name)
                c.addWidget(title);n,t=self.files.get(k,(0,''));desc=size(n)+'   '+t if t else '服务器暂无此文件'
                if k in self.missing:desc='本地文件缺失  ·  服务器保留'
                if k in pending:desc=('已暂停' if self.paused else '等待传输')+('  ↓' if pending[k]=='down' else '  ↑')
                if self.active and self.active[1]==k and self.active[0] in ('up','down'):desc='正在传输…'
                if self.active and self.active[:2]==('verify',k):desc='正在核对文件内容…'
                detail=label(desc,'muted');detail.setStyleSheet('font-size:11px');c.addWidget(detail);self.cards[k]=detail
                if self.filterBtn.isChecked() and k in self.links:
                    path=label(self.fontMetrics().elidedText(self.links[k][0],Qt.ElideMiddle,self.width()-178-indent),'muted');c.addWidget(path)
                h.addLayout(c,1)
                if mini:
                    f.setFixedHeight(27);f.setStyleSheet('QFrame#card{border-radius:7px}')
                    h.setContentsMargins(3+indent,0,2,0);h.setSpacing(4);detail.hide()
                    title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
                    title.setStyleSheet('text-align:left;font-size:12px;font-weight:500')
                    title.setText(title.fontMetrics().elidedText(name,Qt.ElideMiddle,self.width()-86-indent))
                state='held' if k in self.held and k in self.links else 'missing' if k in self.missing else 'linked' if k in self.links else 'remote'
                bolt=button('',lambda k=k:self.toggleFile(k));bolt.setCursor(Qt.PointingHandCursor);bolt.setFixedSize(30,32);bolt.setIcon(QIcon(glyph(state)));bolt.setIconSize(QSize(23,23))
                if mini:bolt.setFixedSize(24,24);bolt.setIconSize(QSize(19,19))
                bolt.setObjectName(state);bolt.setToolTip(dict(held='已暂停 · 点击继续同步',missing='本地文件缺失',linked='已连接 · 点击暂停此文件',remote='仅服务器 · 未连接')[state])
                if state=='held' and not mini:detail.setText('已暂停  ·  '+desc)
                h.addWidget(bolt);f.setToolTip(k+'\n'+self.links.get(k,['未链接'])[0])
                self.rows[k]=f
                for item in [f,title,bolt,icon,detail]:
                    self.bindDrag(item,k)
                    item.setContextMenuPolicy(Qt.CustomContextMenu);item.customContextMenuRequested.connect(lambda _,k=k:self.menu(k))
                v.addWidget(f)
        layout('',0)
        self.scroll.setWidget(w);self.scroll.verticalScrollBar().setValue(y)
        if mini:
            height=sum(25 if key in self.folders else 29 for key in self.rows)+32
            self.resize(self.width(),max(65,min(264,height)))
if __name__=='__main__':
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setApplicationName('轻链同步');app.setApplicationVersion(VERSION)
    lock=QLockFile(str(Path(tempfile.gettempdir())/'LightRsyncFiles.lock'))
    from PySide6.QtNetwork import QLocalServer,QLocalSocket
    channel='LightRsyncFiles-show-'+os.environ.get('USERNAME','')
    if not lock.tryLock(100):
        client=QLocalSocket();client.connectToServer(channel);client.waitForConnected(1000);sys.exit()
    w=Window();server=QLocalServer()
    def showExisting():
        client=server.nextPendingConnection()
        if client:client.deleteLater()
        w.restore()
    server.newConnection.connect(showExisting);server.listen(channel)
    w.show();sys.exit(app.exec())
