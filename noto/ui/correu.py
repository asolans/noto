"""Còpia de seguretat per correu: el compte i l'enviament (`01 - Format.md`, §36).

L'enviament va en un fil a part, i mentrestant es pot continuar escrivint: el que s'envia ja és
a la memòria."""

from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from ..i18n import _
from ..nucli import copia_correu as cc
from .estil_panell import Casella, Desplegable, Nombre, paper, vesteix_dialeg


class FormulariCorreu(QWidget):
    """A qui s'envia i amb quin compte: al diàleg del primer enviament i a Preferències → Correu. No
    desa res: ho fa la finestra amb `valors` (`FinestraPrincipal._desa_correu`)."""

    canviat = Signal()

    def __init__(self, compte: cc.Compte, desada: str = "", pare: QWidget | None = None):
        """`desada` és el que diu el camp de la contrasenya, buit, mentre val la que ja hi ha."""
        super().__init__(pare)
        self._abans, self._desada = compte, desada
        self._servidor_proposat = ""
        explicacio = QLabel(_(
            "El projecte sencer s'envia comprimit en un fitxer adjunt, amb el teu compte de correu. "
            "El correu el pot llegir qui tingui accés a la bústia."))
        explicacio.setWordWrap(True)

        self.destinatari = QLineEdit(compte.destinatari)
        self.remitent = QLineEdit(compte.remitent)
        self.contrasenya = QLineEdit()
        self.contrasenya.setEchoMode(QLineEdit.EchoMode.Password)
        self.recorda = Casella(_("Recorda-la al clauer del sistema"))
        self.recorda.setChecked(True)
        self.servidor = QLineEdit(compte.servidor)
        self.servidor.setPlaceholderText("smtp.exemple.cat")
        self.seguretat = Desplegable()
        self.seguretat.addItem("TLS", cc.TLS)
        self.seguretat.addItem("STARTTLS", cc.STARTTLS)
        self.seguretat.setCurrentIndex(max(0, self.seguretat.findData(compte.seguretat)))
        self.port = Nombre()
        self.port.setRange(1, 65535)
        self.port.setValue(compte.port)
        self.usuari = QLineEdit(compte.usuari)
        self.usuari.setPlaceholderText(_("El mateix que l'adreça"))
        self.nota = QLabel()
        self.nota.setWordWrap(True)
        paper(self.nota, "nota")

        form = QFormLayout()
        form.addRow(_("&Envia la còpia a:"), self.destinatari)
        form.addRow(_("&La teva adreça:"), self.remitent)
        form.addRow(_("&Contrasenya:"), self.contrasenya)
        form.addRow("", self.recorda)
        form.addRow(_("&Servidor de sortida (SMTP):"), self.servidor)
        form.addRow(_("Se&guretat:"), self.seguretat)
        form.addRow(_("&Port:"), self.port)
        form.addRow(_("&Usuari:"), self.usuari)
        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.addWidget(explicacio)
        capsa.addLayout(form)
        capsa.addWidget(self.nota)

        self.remitent.textChanged.connect(self._proposa_servidor)
        self.seguretat.currentIndexChanged.connect(self._proposa_port)
        for camp in (self.destinatari, self.remitent, self.contrasenya, self.servidor, self.usuari):
            camp.textChanged.connect(self._actualitza)
        self._proposa_servidor()
        self._actualitza()

    def _proposa_servidor(self) -> None:
        """Els dels correus coneguts, si l'usuari no n'ha escrit cap altre."""
        if self.servidor.text().strip() not in ("", self._servidor_proposat):
            return
        proposta = cc.servidor_de(self.remitent.text().strip())
        if proposta is None:
            if self._servidor_proposat:
                self.servidor.clear()
                self._servidor_proposat = ""
            return
        self._servidor_proposat, port, seguretat = proposta
        self.servidor.setText(self._servidor_proposat)
        self.seguretat.setCurrentIndex(self.seguretat.findData(seguretat))
        self.port.setValue(port)

    def _proposa_port(self) -> None:
        if self.port.value() in cc.PORTS.values():
            self.port.setValue(cc.PORTS[self.seguretat.currentData()])

    def val_la_desada(self) -> bool:
        return bool(self._desada) and self.compte().clau == self._abans.clau

    def _actualitza(self) -> None:
        self.contrasenya.setPlaceholderText(self._desada if self.val_la_desada() else "")
        if self.servidor.text().strip().lower() == "smtp.gmail.com":
            self.nota.setText(_(
                "Google no accepta la contrasenya de sempre: cal una contrasenya d'aplicació, que es crea a "
                "myaccount.google.com/apppasswords amb la verificació en dos passos activada."))
        else:
            self.nota.setText(_(
                "El servidor i el port els diu l'ajuda del teu correu. Alguns serveis demanen una "
                "contrasenya d'aplicació, i d'altres (Outlook.com) no admeten programes que envien amb contrasenya."))
        self.canviat.emit()

    def compte(self) -> cc.Compte:
        remitent, usuari = self.remitent.text().strip(), self.usuari.text().strip()
        return cc.Compte(self.destinatari.text().strip(), remitent, self.servidor.text().strip(),
                         self.port.value(), self.seguretat.currentData(), "" if usuari == remitent else usuari)

    def valors(self) -> tuple[cc.Compte, str | None, bool]:
        """(compte, contrasenya, recorda-la); la contrasenya és `None` si continua valent la desada."""
        return self.compte(), self.contrasenya.text() or None, self.recorda.isChecked()

    def tocat(self) -> bool:
        """Si hi ha res per desar."""
        return self.valors() != (self._abans, None, True)


class DialegCorreu(QDialog):
    """El compte, quan en falta alguna cosa per enviar la còpia."""

    def __init__(self, compte: cc.Compte, te_contrasenya: bool, pare: QWidget | None = None):
        super().__init__(pare)
        self.setWindowTitle(_("Còpia de seguretat per correu"))
        self.formulari = FormulariCorreu(compte, _("Desada") if te_contrasenya else "")
        self.valors = self.formulari.valors
        self.botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setText(_("&Desa i envia"))
        self.botons.accepted.connect(self.accept)
        self.botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addWidget(self.formulari)
        capsa.addWidget(self.botons)
        self.formulari.canviat.connect(self._actualitza)
        self._actualitza()
        vesteix_dialeg(self)
        self.ensurePolished()
        self.resize(560, max(capsa.heightForWidth(560), capsa.sizeHint().height()))
        if compte.complet():
            self.formulari.contrasenya.setFocus()

    def _actualitza(self) -> None:
        f = self.formulari
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            f.compte().complet() and (f.val_la_desada() or bool(f.contrasenya.text())))


class Enviament(QObject):
    """Un correu que surt. `envia()` s'executa al fil i no pot tocar cap giny."""

    acabat = Signal(object, object)  # aquest enviament i l'error (None: enviat)

    def __init__(self, envia: Callable[[], None], destinatari: str, mida: str, parent: QObject | None = None):
        super().__init__(parent)
        self._envia = envia
        self.destinatari, self.mida = destinatari, mida

    def comenca(self) -> None:
        threading.Thread(target=self._fes, name="noto-correu", daemon=True).start()

    def _fes(self) -> None:
        error = None
        try:
            self._envia()
        except cc.ErrorCorreu as e:
            error = e
        except Exception as e:  # noqa: BLE001: el fil sempre ha de dir que ha acabat
            error = cc.ErrorCorreu(str(e) or type(e).__name__)
        try:
            self.acabat.emit(self, error)
        except RuntimeError:  # la finestra ja s'ha tancat
            pass
