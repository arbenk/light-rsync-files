import os,time,tempfile,marshal,types,subprocess,socket,sys
from PyInstaller.archive.readers import CArchiveReader
a=types.ModuleType('compiled')
a.__file__=os.path.abspath('dist/app.py')
exec(marshal.loads(CArchiveReader('dist/轻链同步.exe').extract('app')),a.__dict__)
from pathlib import Path
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtTest import QTest
temp=tempfile.TemporaryDirectory()
a.DATA=Path(temp.name)
server=a.DATA/'server';server.mkdir()
(server/'新 组').mkdir()
(server/'中文 文件.txt').write_bytes(b'test')
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
import secrets
password=secrets.token_urlsafe(24)
secret=a.DATA/'auth'
secret.write_text('test:'+password+'\n')
conf=a.DATA/'test.conf'
conf.write_text(f'''use chroot = no
port = {port}
address = 127.0.0.1
[documents]
path = {a.unix(server)}
auth users = test
strict modes = false
secrets file = {a.unix(secret)}
read only = false
''',encoding='utf8')
daemon=subprocess.Popen([str(a.BIN/'rsync.exe'),'--daemon','--no-detach','--config='+a.unix(conf)],env=dict(os.environ,LANG='C.UTF-8'))
def finish():
    if daemon.poll() is None:
        subprocess.run([str(a.BIN/'kill.exe'),'-W','-TERM',str(daemon.pid)])
        daemon.wait(timeout=5)
import atexit
atexit.register(finish)
time.sleep(.45)
assert daemon.poll() is None
app=QApplication([]);app.setStyle('Fusion')
QMessageBox.warning=lambda *x:print('ERROR',x[2],flush=True)
w=a.Window();w.show();QTest.qWait(150);w.grab().save('build/login.png')
w.host.setText('127.0.0.1');w.port.setText(str(port));w.user.setText('test');w.module.setText('documents')
def wait():
 for i in range(500):
    QTest.qWait(20)
    if not w.active and not w.jobs:return
 raise RuntimeError(w.active)
errors=[]
QMessageBox.warning=lambda *args:errors.append(args[-1])
w.password.setText('wrong-'+password);w.login();wait()
assert not w.loginPath.exists()
assert errors and not w.online and not w.proc.processEnvironment().contains('RSYNC_PASSWORD')
w.password.setText(password);w.login()
wait();assert w.online and '中文 文件.txt' in w.files and '新 组' in w.folders.values()
assert not w.password.text() and password not in w.path.read_text('utf8') and w.url.endswith('/documents/')
assert w.loginPath.exists() and password.encode() not in w.loginPath.read_bytes()
assert a.json.loads(a.protectLogin(w.loginPath.read_bytes(),True))==['127.0.0.1',str(port),'test','documents',password]
def restart():
    global w
    w.timer.stop();w.tray.hide();w.floating.hide();w.hide();w.deleteLater();QTest.qWait(60)
    w=a.Window();w.show();QTest.qWait(100);wait()
restart()
assert w.online and w.autoAttempt and w.module.text()=='documents' and not w.password.text()
secret.write_text('test:'+secrets.token_urlsafe(24)+'\n')
restart()
assert not w.online and not w.loginPath.exists() and not w.password.text()
secret.write_text('test:'+password+'\n')
w.password.setText(password);w.login();wait();assert w.online
w.logout();assert not w.loginPath.exists()
restart();assert not w.online and not w.user.text()
w.user.setText('test');w.module.setText('documents');w.password.setText(password);w.login();wait()
assert w.windowTitle()==w.caption.text()=='轻链同步-test'
assert w.windowFlags() & a.Qt.FramelessWindowHint
QTest.qWait(80)
assert not w.search.isVisible() and w.findBtn.isVisible() and w.filterBtn.text()==w.pauseBtn.text()==''
assert w.sun.x()<w.dismiss.x()
def checkToolbar():
    controls=[w.refreshBtn,w.upBtn,w.newBtn,w.filterBtn,w.pauseBtn,w.settings]
    assert w.findBtn.x()==0
    assert all(b.mapTo(w.bar,a.QPoint()).y()==w.findBtn.y() for b in controls)
    assert all(b.x()-a1.x()==35 for a1,b in zip(controls,controls[1:]))
    assert controls[-1].geometry().right()==w.actionsRow.width()-1
    assert w.refreshBtn.mapTo(w.bar,a.QPoint()).x()>w.findBtn.width()+20
checkToolbar()
assert all(g.width()>0 and g.height()>0 for g in w.edges)
w.findBtn.click();QTest.qWait(100)
assert w.search.isVisible() and not any(b.isVisible() for b in (w.upBtn,w.newBtn,w.filterBtn,w.pauseBtn,w.settings,w.sun,w.refreshBtn))
w.search.setText('中文');QTest.qWait(120);assert list(w.cards)==['中文 文件.txt'];w.grab().save('build/search.png')
w.search.setText('新 组');assert len(w.rows)==1 and not w.cards
w.findBtn.click();QTest.qWait(100);assert not w.search.isVisible() and w.settings.isVisible() and not w.search.text()
w.activateWindow();QTest.qWait(100)
QTest.keyClick(w,a.Qt.Key_F,a.Qt.ControlModifier);QTest.qWait(80)
assert w.search.isVisible() and w.search.hasFocus()
QTest.keyClick(w.search,a.Qt.Key_Escape);QTest.qWait(80)
assert not w.search.isVisible() and w.refreshBtn.isVisible() and w.sun.isVisible()
snapshot=(w.files,w.folders,w.order)
w.files={name:(123456,'2026/12/30 11:32:00') for name in ['产品说明.pdf','场景原画.png','工作计划.xlsx','项目记录.txt']}
w.folders={};w.order=[];w.render();w.info('空闲   ·   4 个文件');QTest.qWait(150)
assert len(w.rows)==4 and w.scroll.verticalScrollBar().maximum()==0 and w.size()==a.QSize(358,388)
checkToolbar()
QTest.mouseMove(w.caption);QTest.qWait(80);w.grab().save('build/four.png')
QTest.mouseMove(w.refreshBtn);QTest.qWait(100);w.grab().save('build/refresh-hover.png')
QTest.mouseMove(w.caption);QTest.qWait(80)
w.theme();QTest.qWait(100);w.grab().save('build/four-dark.png');w.theme()
w.files['额外.txt']=(100,'2026/12/30 11:32:00');w.render();QTest.qWait(100);assert w.scroll.verticalScrollBar().maximum()>0
w.files,w.folders,w.order=snapshot;w.render()
p=Path(temp.name)/'本地 测试.txt';p.write_bytes(b'hello')
k='新 组/'+p.name
w.enqueue('up',k,str(p),True);wait();assert k in w.links
r=server/k
assert r.read_bytes()==b'hello'
w.unlink(k)
old=r.stat().st_mtime_ns
os.utime(p,(1700000000,1700000000))
ops=[];w.proc.started.connect(lambda:ops.append(w.active[0]) if w.active[0]!='pushLayout' else None)
dialogs=[]
original=a.QMessageBox
class Cancel(original):
    def exec(self):dialogs.append(self.windowTitle());return 0
a.QMessageBox=Cancel
w.enqueue('check',k,str(p));wait()
assert ops==['check','verify'] and not dialogs and k in w.links and r.stat().st_mtime_ns==old,(ops,dialogs,w.raw)
opened=[]
class Desktop:
    def openUrl(u):opened.append(Path(u.toLocalFile()));return True
a.QDesktopServices=Desktop
def checkIcon(mode):
    row=w.rows[k]
    title=row.findChild(a.QLabel,'filename')
    icon=row.findChild(a.QPushButton,'formatIcon')
    assert icon.isVisible() and title is not None
    count=len(opened)
    QTest.mouseMove(title);QTest.qWait(100)
    QTest.mouseClick(title,a.Qt.LeftButton)
    assert len(opened)==count
    w.grab().save('build/'+mode+'-row.png')
    QTest.mouseMove(icon);QTest.qWait(100)
    w.grab().save('build/'+mode+'-icon.png')
    QTest.mouseClick(icon,a.Qt.LeftButton)
    assert len(opened)==count+1 and opened[-1]==p
checkIcon('full')
w.theme();QTest.qWait(100);checkIcon('night-full');w.theme()
w.unlink(k);p.write_bytes(b'other');os.utime(p,ns=(old,old))
ops.clear();w.enqueue('check',k,str(p));wait()
assert dialogs and k not in w.links and ops==['check','verify'] and r.read_bytes()==b'hello'
a.QMessageBox=original
p.write_bytes(b'hello');w.enqueue('check',k,str(p));wait();assert k in w.links
w.rows[k].findChild(a.QPushButton,'linked').click()
assert k in w.held and k in w.links
p.write_bytes(b'paused');w.scan();w.scan();wait();assert r.read_bytes()==b'hello'
w.pause();w.pause();w.scan();wait();assert r.read_bytes()==b'hello'
QTest.qWait(120);w.grab().save('build/held.png')
w.trayMenu()
def compact():
    return next(x for x in w.trayPopup.actions() if x.text()=='超精简模式')
compact().trigger();QTest.qWait(150);w.grab().save('build/mini.png')
assert w.compact and w.width()<=200 and not w.search.isVisible(),w.size()
w.logout();assert not w.proc.processEnvironment().contains('RSYNC_PASSWORD');w.user.setText('test');w.module.setText('documents');w.password.setText(password);w.login();wait();QTest.qWait(120)
assert w.compact and k in w.held and k in w.links and r.read_bytes()==b'hello'
w.trayMenu();assert compact().isChecked();checkIcon('tiny')
other=p.with_name('different.txt');other.write_bytes(b'original')
w.enqueue('up',other.name,str(other),True);wait()
other.write_bytes(b'other updated');w.scan();w.scan();wait()
assert (server/other.name).read_bytes()==other.read_bytes() and r.read_bytes()==b'hello'
w.enqueue('del',other.name);wait()
w.theme();QTest.qWait(100);checkIcon('dark');w.grab().save('build/mini-dark.png');w.theme()
w.rows[k].findChild(a.QPushButton,'held').click();wait()
assert k not in w.held and r.read_bytes()==p.read_bytes()
compact().trigger();QTest.qWait(120);assert not w.compact and w.findBtn.isVisible()
p.write_bytes(b'world!!');w.scan();w.scan();wait();assert r.read_bytes()==p.read_bytes()
w.refresh();wait();QTest.qWait(150)
folder=next(iter(w.folders))
QTest.mouseMove(w.rows[folder]);QTest.qWait(120);w.grab().save('build/folder-hover.png')
w.rows[folder].click();assert folder in w.closedGroups
w.rows[folder].click();assert folder not in w.closedGroups
QTest.mouseMove(w.caption);QTest.qWait(120);w.grab().save('build/panel.png')
assert w.tray.isVisible()
w.dismiss.click();QTest.qWait(150);assert not w.isVisible() and not w.exiting
p.write_bytes(b'background');w.scan();w.scan();wait();assert r.read_bytes()==p.read_bytes()
w.trayAction(a.QSystemTrayIcon.Trigger);QTest.qWait(100);assert w.isVisible()
w.trayMenu();assert len(w.trayPopup.actions())==6
w.filterBtn.click();assert set(w.cards)=={k} and w.filterBtn.text()=='' and w.filterBtn.toolTip()=='显示全部文件 · 已连接 1'
w.filterBtn.click();assert len(w.cards)==2
w.toggleFloat();w.floating.setText('↑ 上传   1.23MB/s');QTest.qWait(100);w.floating.grab().save('build/float.png')
w.theme();w.pause();QTest.qWait(100);w.floating.grab().save('build/night.png');w.pause();w.unlink(k)
dest=p.with_name('copy.txt');w.enqueue('down',k,str(dest),True);wait();assert dest.read_bytes()==p.read_bytes()
w.unlink(k);w.openFile(k);assert opened[-1]==dest
w.enqueue('del',k);wait();assert not r.exists() and dest.exists()
ops.clear()
group=w.setGroup('分组');wait()
assert not ops and not (server/'分组').exists()
w.enqueue('up',k,str(p),True);wait();p.unlink();w.scan();w.scan();assert r.exists()
QTest.qWait(100);w.grab().save('build/dark.png')
assert w.scroll.widget().findChild(a.QPushButton,'missing')
w.filterBtn.click();assert set(w.cards)=={k} and w.filterBtn.text()=='' and w.filterBtn.toolTip()=='显示全部文件 · 已连接 1'
w.filterBtn.click()
ops.clear()
w.place(group,'中文 文件.txt','before');wait();assert list(w.rows)[0]==group
w.place(k,group,'into');w.setGroup('工作',group)
assert w.parents[k]==group and r.exists() and not ops
w.fold(group);assert k not in w.rows
w.fold(group);assert k in w.rows
w.refresh();wait();assert list(w.rows)[0]==group and w.parents[k]==group
p.write_bytes(b'changed');w.scan();w.scan();wait();assert r.read_bytes()==p.read_bytes()
w.groupChoice=lambda key:False
ops.clear();w.deleteGroup(group);wait()
assert w.order[-1]==k and k in w.links and not ops and r.exists() and w.parents[k]==''
group=w.setGroup('项目资料')
q=p.with_name('计划.txt');q.write_bytes(b'plan')
w.upload([str(q)],group);wait()
assert w.parents[q.name]==group and (server/q.name).is_file() and not (server/'项目资料').exists()
w.place(k,group,'into')
w.grab().save('build/groups.png');wait()
meta=server/'.rsynclink'
assert meta.is_file() and '.rsynclink' not in w.files
data=a.json.loads(meta.read_text('utf8'))
assert set(data)=={'names','parents','order','version'} and data['parents'][k]==group
assert str(p.parent) not in str(data)
old=w;old.hide();old.timer.stop();old.tray.hide();old.floating.hide()
a.DATA=a.DATA/'fresh'
w=a.Window();w.host.setText('127.0.0.1');w.port.setText(str(port));w.user.setText('test');w.module.setText('documents');w.password.setText(password);w.login();wait()
assert w.online and w.parents[k]==group and w.folders[group]=='项目资料' and w.order==old.order and not w.links and '.rsynclink' not in w.files
w.timer.stop();w.tray.hide();w.hide();w=old;w.show();w.timer.start()

w.groupChoice=lambda key:True
w.ask=lambda text:False
ops.clear();w.deleteGroup(group)
assert group in w.folders and not ops
w.ask=lambda text:True
w.deleteGroup(group);wait()
assert ops==['del','del'] and group not in w.folders and not r.exists() and not (server/q.name).exists()
assert p.exists() and q.exists() and k not in w.links and q.name not in w.links
assert (server/'新 组').is_dir() and (server/'中文 文件.txt').is_file()
file='中文 文件.txt'
class Save:
    def getSaveFileName(*args):return str(dest),''
a.QFileDialog=Save
w.download(file);wait();assert file in w.links
w.ask=lambda text:False
w.download(file);wait();assert file not in w.links and dest.read_bytes()==(server/file).read_bytes()
assert not a.json.loads(meta.read_text('utf8'))['parents']
w.logout();assert not w.proc.processEnvironment().contains('RSYNC_PASSWORD');w.user.setText('test');w.module.setText('documents');w.password.setText(password);w.login();wait()
assert w.online and group not in w.folders and '.rsynclink' not in w.rows
w.logout();meta.write_bytes(b'broken')
warnings=[]
a.QMessageBox.warning=lambda *args:warnings.append(args[-1])
w.user.setText('test');w.module.setText('documents');w.password.setText(password);w.login();wait()
assert w.online and warnings and w.metaBlocked
w.setGroup('仅本机');wait();assert meta.read_bytes()==b'broken'
w.quitApp();assert not w.tray.isVisible();finish();print('PASS')
