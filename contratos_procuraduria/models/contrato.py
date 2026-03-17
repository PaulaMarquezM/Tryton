from datetime import date
from trytond.model import ModelSQL, ModelView, Workflow, fields
from trytond.pool import Pool
from trytond.pyson import Eval


class Contrato(Workflow, ModelSQL, ModelView):
    "Contrato Procuraduría"
    __name__ = 'contratos_procuraduria.contrato'

    # --- Identificación ---
    number = fields.Char("Número de Contrato", required=True)
    internal_number = fields.Char("Número Interno")
    name = fields.Char("Descripción / Objeto", required=True)

    # --- Partes ---
    party_name = fields.Char("Contratista / Proveedor")

    # --- Tipo ---
    type_contract = fields.Selection([
        ('bienes', 'Bienes'),
        ('servicios', 'Servicios'),
        ('obras', 'Obras'),
        ('consultoria', 'Consultoría'),
        ('otros', 'Otros'),
    ], "Tipo de Contrato")

    # --- Fechas ---
    register_date = fields.Date("Fecha de Registro")
    start_date = fields.Date("Fecha de Inicio", required=True)
    dias_maximos = fields.Integer("Días Máximos", required=True)
    end_date = fields.Date("Fecha de Fin")

    # --- Valores ---
    valor_total = fields.Numeric("Valor Total", digits=(16, 2))
    impuesto = fields.Numeric("Impuesto", digits=(16, 2))
    presupuesto_anual = fields.Numeric("Presupuesto Anual", digits=(16, 2))
    certificado = fields.Char("Certificado")

    # --- Estado ---
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('seguimiento', 'En Seguimiento'),
        ('completado', 'Completado'),
    ], "Estado", readonly=True, required=True)

    # --- Notificación ---
    email_notificacion = fields.Char("Email de Notificación")

    # --- Campos calculados ---
    dias_transcurridos = fields.Function(
        fields.Integer("Días Transcurridos"), '_get_dias')
    dias_restantes = fields.Function(
        fields.Integer("Días Restantes"), '_get_dias')
    semaforo = fields.Function(
        fields.Char("Semáforo"), 'get_semaforo')

    @staticmethod
    def default_state():
        return 'draft'

    @staticmethod
    def default_register_date():
        return date.today()

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls._transitions = {
            ('draft', 'seguimiento'),
            ('seguimiento', 'completado'),
        }
        cls._buttons = {
            'iniciar_seguimiento': {
                'invisible': Eval('state') != 'draft',
                'depends': ['state'],
            },
            'reenviar_notificacion': {
                'invisible': Eval('state') != 'seguimiento',
                'depends': ['state'],
            },
            'completar': {
                'invisible': Eval('state') != 'seguimiento',
                'depends': ['state'],
            },
        }

    @classmethod
    def _get_dias(cls, contratos, name):
        result = {}
        hoy = date.today()
        for contrato in contratos:
            if contrato.start_date and contrato.dias_maximos:
                transcurridos = (hoy - contrato.start_date).days
                if name == 'dias_transcurridos':
                    result[contrato.id] = max(0, transcurridos)
                else:
                    result[contrato.id] = max(0, contrato.dias_maximos - transcurridos)
            else:
                result[contrato.id] = 0
        return result

    @classmethod
    def get_semaforo(cls, contratos, name):
        dias_map = cls._get_dias(contratos, 'dias_restantes')
        result = {}
        for contrato in contratos:
            dias = dias_map.get(contrato.id, 0)
            if dias > 10:
                result[contrato.id] = 'Verde'
            elif dias >= 5:
                result[contrato.id] = 'Ámbar'
            elif dias >= 1:
                result[contrato.id] = 'Rojo'
            else:
                result[contrato.id] = 'Negro'
        return result

    @classmethod
    @ModelView.button
    @Workflow.transition('seguimiento')
    def iniciar_seguimiento(cls, contratos):
        for contrato in contratos:
            contrato._enviar_email_notificacion("INICIO DE SEGUIMIENTO")

    @classmethod
    @ModelView.button
    def reenviar_notificacion(cls, contratos):
        for contrato in contratos:
            if contrato.state == 'seguimiento':
                contrato._enviar_email_notificacion("RECORDATORIO")

    @classmethod
    @ModelView.button
    @Workflow.transition('completado')
    def completar(cls, contratos):
        pass

    @classmethod
    def completar_por_numero(cls, numero):
        """Busca un contrato en seguimiento por número y lo marca como completado."""
        contratos = cls.search([
            ('number', '=', numero),
            ('state', '=', 'seguimiento'),
        ])
        if contratos:
            cls.completar(contratos)
            return True
        return False

    def _enviar_email_notificacion(self, motivo="NOTIFICACIÓN"):
        if not self.email_notificacion:
            return

        from trytond.sendmail import sendmail_transactional
        from trytond.config import config
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        dias_restantes = self.dias_restantes or 0

        colores = {
            'verde': {
                'bg': '#1a7f4b', 'badge': '#e6f4ec',
                'texto': '#1a7f4b', 'etiqueta': 'VERDE',
            },
            'ambar': {
                'bg': '#c87700', 'badge': '#fff8e6',
                'texto': '#c87700', 'etiqueta': 'ÁMBAR',
            },
            'rojo': {
                'bg': '#c0392b', 'badge': '#fdecea',
                'texto': '#c0392b', 'etiqueta': 'ROJO',
            },
            'negro': {
                'bg': '#1a1a1a', 'badge': '#f0f0f0',
                'texto': '#1a1a1a', 'etiqueta': 'NEGRO — VENCIDO',
            },
        }
        semaforo_key = self.semaforo.lower().split()[0] if self.semaforo else 'negro'
        c = colores.get(semaforo_key, colores['negro'])

        asunto = (
            f"[{c['etiqueta']}] {motivo} — "
            f"Contrato {self.number} — {dias_restantes} días restantes"
        )

        html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"/></head>
<body style="margin:0;padding:0;background:#f4f6f8;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0"
         style="background:#f4f6f8;padding:32px 0;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0"
             style="background:#ffffff;border-radius:8px;
                    box-shadow:0 2px 8px rgba(0,0,0,0.08);overflow:hidden;">

        <tr>
          <td style="background:{c['bg']};padding:28px 36px;">
            <p style="margin:0;color:rgba(255,255,255,0.85);font-size:12px;
                      letter-spacing:1px;text-transform:uppercase;">
              Contratos Procuraduría — {motivo}
            </p>
            <h1 style="margin:8px 0 0;color:#ffffff;font-size:24px;font-weight:700;">
              Contrato {self.number}
            </h1>
          </td>
        </tr>

        <tr>
          <td style="padding:24px 36px 0;">
            <span style="display:inline-block;background:{c['badge']};
                         color:{c['texto']};font-weight:700;font-size:13px;
                         padding:6px 14px;border-radius:20px;
                         border:1px solid {c['texto']};">
              &#9679; Semáforo {c['etiqueta']}
            </span>
            &nbsp;
            <span style="display:inline-block;background:#f0f4ff;color:#3d5afe;
                         font-weight:700;font-size:13px;padding:6px 14px;
                         border-radius:20px;border:1px solid #3d5afe;">
              {dias_restantes} días restantes
            </span>
          </td>
        </tr>

        <tr>
          <td style="padding:24px 36px;">
            <table width="100%" cellpadding="0" cellspacing="0"
                   style="border-collapse:collapse;font-size:14px;">
              <tr>
                <td colspan="2" style="padding:0 0 12px;font-weight:700;
                                       font-size:15px;color:#333;
                                       border-bottom:2px solid #eee;">
                  Información del Contrato
                </td>
              </tr>
              <tr>
                <td style="padding:10px 0;color:#666;width:40%;border-bottom:1px solid #f0f0f0;">Número de Contrato</td>
                <td style="padding:10px 0;color:#222;font-weight:600;border-bottom:1px solid #f0f0f0;">{self.number or '—'}</td>
              </tr>
              <tr>
                <td style="padding:10px 0;color:#666;width:40%;border-bottom:1px solid #f0f0f0;">Descripción</td>
                <td style="padding:10px 0;color:#222;font-weight:600;border-bottom:1px solid #f0f0f0;">{self.name or '—'}</td>
              </tr>
              <tr>
                <td style="padding:10px 0;color:#666;width:40%;border-bottom:1px solid #f0f0f0;">Contratista</td>
                <td style="padding:10px 0;color:#222;font-weight:600;border-bottom:1px solid #f0f0f0;">{self.party_name or '—'}</td>
              </tr>
              <tr>
                <td style="padding:10px 0;color:#666;width:40%;border-bottom:1px solid #f0f0f0;">Fecha de Inicio</td>
                <td style="padding:10px 0;color:#222;font-weight:600;border-bottom:1px solid #f0f0f0;">{str(self.start_date) if self.start_date else '—'}</td>
              </tr>
              <tr>
                <td style="padding:10px 0;color:#666;width:40%;border-bottom:1px solid #f0f0f0;">Días Máximos</td>
                <td style="padding:10px 0;color:#222;font-weight:600;border-bottom:1px solid #f0f0f0;">{self.dias_maximos or '—'}</td>
              </tr>
              <tr>
                <td style="padding:10px 0;color:#666;width:40%;border-bottom:1px solid #f0f0f0;">Días Transcurridos</td>
                <td style="padding:10px 0;color:#222;font-weight:600;border-bottom:1px solid #f0f0f0;">{self.dias_transcurridos}</td>
              </tr>
            </table>
          </td>
        </tr>

        <tr>
          <td style="padding:0 36px 28px;">
            <table width="100%" cellpadding="12" cellspacing="0"
                   style="background:{c['badge']};border-left:4px solid {c['bg']};
                          border-radius:4px;font-size:13px;color:#444;">
              <tr><td>
                El contrato <strong>{self.number}</strong> tiene
                <strong>{dias_restantes} días restantes</strong>.
                Por favor tome las acciones necesarias.
              </td></tr>
            </table>
          </td>
        </tr>

        <tr>
          <td style="background:#f4f6f8;padding:16px 36px;
                     border-top:1px solid #e8eaed;font-size:11px;
                     color:#999;text-align:center;">
            Mensaje automático — Sistema de Contratos Procuraduría — No responder
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

        texto = (
            f"[{c['etiqueta']}] {motivo} — Contrato {self.number}\n"
            f"{'=' * 50}\n\n"
            f"Número:             {self.number}\n"
            f"Descripción:        {self.name}\n"
            f"Contratista:        {self.party_name or '—'}\n"
            f"Fecha de Inicio:    {self.start_date or '—'}\n"
            f"Días Máximos:       {self.dias_maximos or '—'}\n"
            f"Días Transcurridos: {self.dias_transcurridos}\n"
            f"Días Restantes:     {dias_restantes}\n\n"
            f"Por favor tome las acciones necesarias.\n\n"
            f"— Mensaje automático, no responder."
        )

        from_addr = config.get('email', 'from',
            default='contratos@procuraduria.local')

        msg = MIMEMultipart('alternative')
        msg['Subject'] = asunto
        msg['From'] = from_addr
        msg['To'] = self.email_notificacion
        msg.attach(MIMEText(texto, 'plain', 'utf-8'))
        msg.attach(MIMEText(html, 'html', 'utf-8'))

        sendmail_transactional(from_addr, [self.email_notificacion], msg)
