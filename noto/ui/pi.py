"""Mode esclau (`01 - Format.md`, §29): la connexió que vigila el document a la Pi.

Un `QProcess` amb l'ordre `pi.ordre_vigila`: la sortida es llegeix a mesura que arriba,
sense aturar la interfície. La resta (enviar, recollir) són ordres curtes de
`noto.nucli.pi`."""

from __future__ import annotations

from PySide6.QtCore import QObject, QProcess, Signal

from ..i18n import _
from ..nucli import pi


class VigilantPi(QObject):
    document = Signal(bytes)  # el document tal com s'ha desat a la Pi
    connectat = Signal()  # la Pi ha respost per primera vegada
    acabat = Signal()  # s'ha sortit de Phileas a la Pi
    perdut = Signal(str)  # la connexió s'ha tallat sense acabar

    def __init__(self, base: list[str], carpeta: str, nom: str, parent: QObject | None = None,
                 des_de_zero: bool = False) -> None:
        """`des_de_zero`: el document arriba de seguida, encara que no hagi canviat a la Pi."""
        super().__init__(parent)
        self.base, self.carpeta, self.nom = base, carpeta, nom
        self.des_de_zero = des_de_zero
        self._lector = pi.Lector()
        self._connectat = False
        self._acabat = False
        self._aturat = False
        self._proces = QProcess(self)
        self._proces.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._proces.readyReadStandardOutput.connect(self._llegeix)
        self._proces.finished.connect(self._ha_acabat)
        self._proces.errorOccurred.connect(self._error)

    def comenca(self) -> None:
        self._proces.start(self.base[0], self.base[1:] + [pi.ordre_vigila(self.carpeta, self.nom, des_de_zero=self.des_de_zero)])

    def atura(self) -> None:
        """Talla la connexió; a la Pi, el bucle plega tot sol (`NOTO-VIU`)."""
        self._aturat = True
        if self._proces.state() != QProcess.ProcessState.NotRunning:
            self._proces.kill()
            self._proces.waitForFinished(2000)

    def en_marxa(self) -> bool:
        return self._proces.state() != QProcess.ProcessState.NotRunning

    def _llegeix(self) -> None:
        for e in self._lector.afegeix(bytes(self._proces.readAllStandardOutput())):
            if not self._connectat:
                self._connectat = True
                self.connectat.emit()
            if e.tipus == "document":
                self.document.emit(e.dades)
            elif e.tipus == "fi":
                self._acabat = True
                self.acabat.emit()

    def _ha_acabat(self, *_args) -> None:
        self._llegeix()
        if self._acabat or self._aturat:
            return
        detall = bytes(self._proces.readAllStandardError()).decode("utf-8", "replace").strip().splitlines()
        self.perdut.emit(detall[-1] if detall else _("La connexió amb la Pi s'ha tallat."))

    def _error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart and not self._aturat:
            self._aturat = True  # finished no arriba
            self.perdut.emit(_("No s'ha trobat l'ordre «{}». Cal un client SSH a l'ordinador.").format(self.base[0]))
