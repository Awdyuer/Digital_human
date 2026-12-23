"""Native Qt controls and high-density line icons for the desktop editor."""
from PySide6.QtCore import Qt,QRectF,QSize,QPointF
from PySide6.QtGui import QPainter,QPen,QPainterPath,QColor,QIcon,QPixmap,QLinearGradient
from PySide6.QtWidgets import QComboBox,QCheckBox,QPushButton

def symbol(name,color='#087afa'):
    img=QPixmap(72,72);img.fill(Qt.transparent)
    p=QPainter(img);p.setRenderHint(QPainter.Antialiasing);p.scale(3,3)
    ink=QColor(color)
    p.setPen(QPen(ink,1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    def line(*coords):
        path=QPainterPath(QPointF(*coords[:2]))
        for i in range(2,len(coords),2):path.lineTo(*coords[i:i+2])
        p.drawPath(path)
    def box(x,y,w,h,r=3):p.drawRoundedRect(QRectF(x,y,w,h),r,r)
    if name=='product':
        box(4,7,16,14,3);line(8,10,8,6);line(16,10,16,6);p.drawArc(QRectF(8,2,8,8),0,180*16)
    elif name=='text':
        box(4,3,16,18);line(8,8,16,8);line(8,12,16,12);line(8,16,13,16)
    elif name=='sound':
        for i,v in enumerate([2,6,9,5,7,2]):line(2+4*i,12-v,2+4*i,12+v)
    elif name=='export':
        line(4,10,4,20,20,20,20,10);line(12,14,12,2);line(7,7,12,2,17,7)
    elif name=='batch':
        for x in [3,13]:
            for y in [3,13]:box(x,y,8,8,2)
    elif name=='folder':line(2,19,2,5,9,5,12,8,22,8,22,19,2,19);line(2,11,22,11)
    elif name=='cloud':
        path=QPainterPath(QPointF(7,19));path.cubicTo(1,19,0,11,6,10);path.cubicTo(7,2,18,3,18,11);path.cubicTo(24,11,23,19,18,19);path.closeSubpath();p.drawPath(path)
    elif name=='play':line(7,4,20,12,7,20,7,4)
    elif name=='back':line(15,5,8,12,15,19)
    elif name=='next':line(9,5,16,12,9,19)
    elif name=='plus':line(12,4,12,20);line(4,12,20,12)
    elif name=='logo':
        grad=QLinearGradient(0,0,20,24);grad.setColorAt(0,'#47c5ff');grad.setColorAt(.55,'#087aff');grad.setColorAt(1,'#3951df')
        p.setPen(Qt.NoPen);p.setBrush(grad);box(0,0,24,24,6)
        p.setBrush(QColor('white'));line(7,6,17,12,7,18,7,6)
        line(18,3,19,6,22,7,19,8,18,11,17,8,14,7,17,6,18,3)
    p.end()
    return QIcon(img)

class Select(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor('#737883'),1.5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        p.translate(self.width()-16,self.height()//2)
        for sign in (1,-1):
            p.drawLine(-3,sign,0,4*sign);p.drawLine(0,4*sign,3,sign)
        p.end()

class Switch(QCheckBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
        p.setBrush(QColor('#007aff' if self.isChecked() else '#c6c9d0'))
        y=(self.height()-20)/2
        p.drawRoundedRect(QRectF(0,y,34,20),10,10)
        p.setBrush(QColor('white'));p.drawEllipse(QRectF(16 if self.isChecked() else 2,y+2,16,16));p.end()

def rounded(src,r):
    im=QPixmap(src.size());im.fill(Qt.transparent)
    p=QPainter(im);p.setRenderHint(QPainter.Antialiasing)
    path=QPainterPath();path.addRoundedRect(QRectF(src.rect()),r,r)
    p.setClipPath(path);p.drawPixmap(0,0,src);p.end()
    return im

CSS="""
QWidget{font:14px "Microsoft YaHei UI";color:#1d1d21}
QDialog,QMessageBox{background:#fafafc}
QFrame#rail{background:#eef0f5;border-right:1px solid #d5d8df}
QFrame#canvas{background:#e3e6ec}
QFrame#inspector,QWidget#page,QScrollArea{background:white;border:0}
QFrame#divider{background:#e5e6eb;border:0}
QLabel,QCheckBox,QSlider{background:transparent}
QLabel#brand{font-size:19px;font-weight:700}
QLabel#heading{font-size:16px;font-weight:600}
QLabel#title{font-size:21px;font-weight:700}
QLabel#muted{color:#696f7a;font-size:13px}
QLabel#category{color:#717783;font-weight:600;font-size:12px;padding-left:9px}
QLabel#tile{background:#f4f5f8;border-radius:14px}
QLabel#online{color:#239553;font-size:12px}
QPushButton{border:1px solid transparent;background:#f0f1f5;color:#26272c;border-radius:8px;min-height:31px;padding:0 10px}
QPushButton:hover{background:#e3e6ec} QPushButton:pressed{background:#d3d8e2}
QPushButton#nav{text-align:left;padding:2px 11px;background:transparent;border-radius:9px}
QPushButton#nav:hover{background:#e2e5ec}
QPushButton#nav:checked{background:#087aff;color:white;font-weight:600}
QPushButton#flat{background:transparent;color:#006ce0;padding:0 3px}
QPushButton#flat:hover{background:#edf5ff}
QPushButton#primary{background:#007aff;color:white;font-size:16px;font-weight:600;border-radius:11px;min-height:43px}
QPushButton#accent{color:#006bda;background:#e6f1ff;font-weight:600}
QPushButton#primary:hover{background:#0067dc}
QPushButton#accent:hover{background:#d4e8ff}
QPushButton:disabled,QComboBox:disabled{color:#9095a1;background:#f5f6f8}
QLineEdit,QComboBox,QTextEdit{border:1px solid #e3e5eb;background:#f7f8fa;border-radius:8px;min-height:32px;padding:0 9px;selection-background-color:#b9dbff;selection-color:#132d49}
QTextEdit{padding:10px;font-size:15px}
QComboBox::drop-down{border:0;width:25px}
QComboBox::down-arrow{image:none}
QComboBox QAbstractItemView{background:white;selection-background-color:#007aff;selection-color:white}
QComboBox:focus,QLineEdit:focus,QTextEdit:focus,QPushButton:focus{border:1px solid #519ffe}
QCheckBox{spacing:8px;min-height:27px}
QCheckBox#toggle::indicator{width:34px;height:20px;border:0;background:transparent}
QSlider{min-height:24px}
QSlider::groove:horizontal{height:4px;background:#cdd1da;border-radius:2px}
QSlider::sub-page:horizontal{background:#007aff;border-radius:2px}
QSlider::handle:horizontal{background:white;border:1px solid #bcc2cd;width:16px;margin:-7px 0;border-radius:9px}
QProgressBar{border:none;background:#edeff3;border-radius:2px}
QProgressBar::chunk{background:#087aff;border-radius:2px}
QScrollBar:vertical{width:7px;background:transparent}
QScrollBar::handle:vertical{border-radius:3px;background:#c4c8cf;min-height:30px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QHeaderView::section{background:#f0f2f6;border:0;padding:9px;font-weight:600}
QPushButton#still{background:#f0f2f5;border:2px solid transparent;border-radius:9px;padding:0}
QPushButton#still:hover{border-color:#9acaff}
QPushButton#still:checked{border-color:#007aff}
QTableWidget{alternate-background-color:#f4f6f9;background:white;gridline-color:#e8ebef;selection-background-color:#dcecff;selection-color:#152f49}
"""
