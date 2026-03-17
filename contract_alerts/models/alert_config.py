from trytond.model import ModelSQL, ModelView, fields
from trytond.pool import Pool, PoolMeta


class Cron(metaclass=PoolMeta):
    __name__ = 'ir.cron'

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls.method.selection.append(
            ('contract_alerts.config|enviar_alertas', "Enviar Alertas de Contratos")
        )


class AlertConfig(ModelSQL, ModelView):
    "Configuracion de Alertas de Contratos"
    __name__ = 'contract_alerts.config'

    # --- Umbrales de semaforo (en dias) ---
    verde_min_dias = fields.Integer(
        "Minimo dias para Verde",
        help="dias_restantes > este valor = verde. Default: 10")
    ambar_min_dias = fields.Integer(
        "Minimo dias para Ambar",
        help="dias_restantes entre este valor y verde_min_dias = ambar. Default: 5")
    rojo_min_dias = fields.Integer(
        "Minimo dias para Rojo",
        help="dias_restantes entre este valor y ambar_min_dias = rojo. Default: 1")
    # Negro = dias_restantes <= 0 (implicito)

    # --- Cargos destinatarios ---
    cargos_destinatarios = fields.Char(
        "Cargos Destinatarios",
        help="Cargos de servidores que reciben alertas, separados por coma. "
             "Ej: Director,Jefe de Contratacion")

    # --- Canales ---
    email_activo = fields.Boolean("Enviar Email")
    notificacion_interna_activa = fields.Boolean("Notificacion Interna Tryton")

    # --- Colores que disparan alerta ---
    alertar_verde = fields.Boolean("Alertar en Verde")
    alertar_ambar = fields.Boolean("Alertar en Ambar")
    alertar_rojo = fields.Boolean("Alertar en Rojo")
    alertar_negro = fields.Boolean("Alertar en Negro")

    @staticmethod
    def default_verde_min_dias():
        return 10

    @staticmethod
    def default_ambar_min_dias():
        return 5

    @staticmethod
    def default_rojo_min_dias():
        return 1

    @staticmethod
    def default_email_activo():
        return True

    @staticmethod
    def default_notificacion_interna_activa():
        return True

    @staticmethod
    def default_alertar_verde():
        return False

    @staticmethod
    def default_alertar_ambar():
        return True

    @staticmethod
    def default_alertar_rojo():
        return True

    @staticmethod
    def default_alertar_negro():
        return True

    def calcular_semaforo(self, dias_restantes):
        """Retorna 'verde', 'ambar', 'rojo' o 'negro' segun dias restantes."""
        verde = self.verde_min_dias if self.verde_min_dias is not None else 10
        ambar = self.ambar_min_dias if self.ambar_min_dias is not None else 5
        rojo = self.rojo_min_dias if self.rojo_min_dias is not None else 1
        if dias_restantes > verde:
            return 'verde'
        elif dias_restantes >= ambar:
            return 'ambar'
        elif dias_restantes >= rojo:
            return 'rojo'
        else:
            return 'negro'

    def get_cargos_lista(self):
        """Retorna lista de cargos desde el campo Char."""
        if not self.cargos_destinatarios:
            return []
        return [c.strip() for c in self.cargos_destinatarios.split(',')
                if c.strip()]

    @classmethod
    def get_config(cls):
        """Retorna la configuracion activa (singleton). Crea una si no existe."""
        configs = cls.search([])
        if configs:
            return configs[0]
        config, = cls.create([{}])
        return config

    @classmethod
    def enviar_alertas(cls):
        """
        Accion principal de alertas. Llamada por el cron o manualmente.

        Flujo por cada resolucion_adjudicacion:
          1. Busca el contrato asociado
          2. Si el contrato esta firmado (fecha_suscripcion o estado='firmado') -> skip
          3. Calcula semaforo desde dias_restantes
          4. Si ese color no tiene alerta activa -> skip
          5. Obtiene servidores por cargo
          6. Envia email y/o notificacion interna segun config
        """
        pool = Pool()
        ResolucionAdjudicacion = pool.get('contratacion.resolucion_adjudicacion')
        Contrato = pool.get('contratacion.contrato')
        Servidor = pool.get('contratacion.servidor')

        config = cls.get_config()
        cargos = config.get_cargos_lista()

        resoluciones = ResolucionAdjudicacion.search([])

        for resolucion in resoluciones:
            contratos = Contrato.search([('id_resolucion', '=', resolucion.id)])
            if not contratos:
                continue

            contrato = contratos[0]

            # Skip si ya firmado
            if contrato.fecha_suscripcion or contrato.estado == 'firmado':
                continue

            dias = resolucion.dias_restantes or 0
            semaforo = config.calcular_semaforo(dias)

            debe_alertar = {
                'verde': config.alertar_verde,
                'ambar': config.alertar_ambar,
                'rojo': config.alertar_rojo,
                'negro': config.alertar_negro,
            }
            if not debe_alertar.get(semaforo):
                continue

            if cargos:
                servidores = Servidor.search([('cargo', 'in', cargos)])
            else:
                servidores = []

            if not servidores:
                continue

            datos = {
                'numero_resolucion': resolucion.numero_resolucion,
                'objeto': resolucion.objeto_contratacion,
                'proveedor': resolucion.proveedor_adjudicado,
                'valor': resolucion.valor_adjudicado,
                'fecha_maxima_firma': resolucion.fecha_maxima_firma,
                'dias_restantes': dias,
                'semaforo': semaforo,
                'numero_contrato': contrato.numero_contrato,
            }

            if config.email_activo:
                cls._enviar_email(servidores, datos)

            if config.notificacion_interna_activa:
                cls._enviar_notificacion_interna(servidores, datos)

    @classmethod
    def _enviar_email(cls, servidores, datos):
        """Envia email de alerta con HTML + texto plano a los servidores."""
        from trytond.sendmail import sendmail_transactional
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        destinatarios = [s.email for s in servidores if s.email]
        if not destinatarios:
            return

        semaforo = datos['semaforo']
        colores = {
            'verde': {'bg': '#1a7f4b', 'badge': '#e6f4ec', 'texto': '#1a7f4b',
                      'etiqueta': 'VERDE'},
            'ambar': {'bg': '#c87700', 'badge': '#fff8e6', 'texto': '#c87700',
                      'etiqueta': 'ÁMBAR'},
            'rojo':  {'bg': '#c0392b', 'badge': '#fdecea', 'texto': '#c0392b',
                      'etiqueta': 'ROJO'},
            'negro': {'bg': '#1a1a1a', 'badge': '#f0f0f0', 'texto': '#1a1a1a',
                      'etiqueta': 'NEGRO — VENCIDO'},
        }
        c = colores.get(semaforo, colores['negro'])

        asunto = (
            f"[{c['etiqueta']}] Contrato {datos['numero_contrato']} — "
            f"{datos['dias_restantes']} días para firma"
        )

        # --- HTML ---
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

        <!-- Cabecera coloreada -->
        <tr>
          <td style="background:{c['bg']};padding:28px 36px;">
            <p style="margin:0;color:rgba(255,255,255,0.85);
                      font-size:12px;letter-spacing:1px;
                      text-transform:uppercase;">Alerta de Contrato</p>
            <h1 style="margin:8px 0 0;color:#ffffff;font-size:24px;
                       font-weight:700;">
              Contrato {datos['numero_contrato']}
            </h1>
          </td>
        </tr>

        <!-- Badge de estado -->
        <tr>
          <td style="padding:24px 36px 0;">
            <span style="display:inline-block;background:{c['badge']};
                         color:{c['texto']};font-weight:700;font-size:13px;
                         padding:6px 14px;border-radius:20px;
                         border:1px solid {c['texto']};">
              &#9679; Semáforo {c['etiqueta']}
            </span>
            &nbsp;
            <span style="display:inline-block;background:#f0f4ff;
                         color:#3d5afe;font-weight:700;font-size:13px;
                         padding:6px 14px;border-radius:20px;
                         border:1px solid #3d5afe;">
              {datos['dias_restantes']} días restantes
            </span>
          </td>
        </tr>

        <!-- Datos del contrato -->
        <tr>
          <td style="padding:24px 36px;">
            <table width="100%" cellpadding="0" cellspacing="0"
                   style="border-collapse:collapse;font-size:14px;">
              <tr>
                <td colspan="2"
                    style="padding:0 0 12px;font-weight:700;font-size:15px;
                           color:#333;border-bottom:2px solid #eee;">
                  Información del Contrato
                </td>
              </tr>
              {cls._fila_tabla('Resolución N°', datos['numero_resolucion'])}
              {cls._fila_tabla('Contrato N°', datos['numero_contrato'])}
              {cls._fila_tabla('Objeto', datos['objeto'])}
              {cls._fila_tabla('Proveedor', datos['proveedor'])}
              {cls._fila_tabla('Valor adjudicado',
                               f"$ {datos['valor']:,.2f}" if datos['valor']
                               else '—')}
              {cls._fila_tabla('Fecha máxima de firma',
                               str(datos['fecha_maxima_firma']))}
            </table>
          </td>
        </tr>

        <!-- Aviso urgencia -->
        <tr>
          <td style="padding:0 36px 28px;">
            <table width="100%" cellpadding="12" cellspacing="0"
                   style="background:{c['badge']};border-left:4px solid {c['bg']};
                          border-radius:4px;font-size:13px;color:#444;">
              <tr><td>
                Por favor gestione la <strong>firma del contrato</strong>
                antes del <strong>{datos['fecha_maxima_firma']}</strong>.
              </td></tr>
            </table>
          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="background:#f4f6f8;padding:16px 36px;
                     border-top:1px solid #e8eaed;font-size:11px;color:#999;
                     text-align:center;">
            Mensaje automático del Sistema de Gestión de Contratos — No responder
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

        # --- Texto plano (fallback) ---
        texto = (
            f"ALERTA {c['etiqueta']} — Contrato {datos['numero_contrato']}\n"
            f"{'=' * 50}\n\n"
            f"Resolución N°:    {datos['numero_resolucion']}\n"
            f"Contrato N°:      {datos['numero_contrato']}\n"
            f"Objeto:           {datos['objeto']}\n"
            f"Proveedor:        {datos['proveedor']}\n"
            f"Valor:            {datos['valor']}\n"
            f"Fecha máx. firma: {datos['fecha_maxima_firma']}\n"
            f"Días restantes:   {datos['dias_restantes']}\n\n"
            f"Por favor gestione la firma del contrato a la brevedad.\n\n"
            f"— Mensaje automático, no responder."
        )

        msg = MIMEMultipart('alternative')
        msg['Subject'] = asunto
        msg['From'] = 'prueba@manabi.gob.ec'
        msg['To'] = ', '.join(destinatarios)
        msg.attach(MIMEText(texto, 'plain', 'utf-8'))
        msg.attach(MIMEText(html, 'html', 'utf-8'))

        sendmail_transactional('alertas@sistema.local', destinatarios, msg)

    @staticmethod
    def _fila_tabla(etiqueta, valor):
        """Genera una fila <tr> para la tabla de datos del email."""
        return (
            f'<tr>'
            f'<td style="padding:10px 0;color:#666;width:40%;'
            f'border-bottom:1px solid #f0f0f0;">{etiqueta}</td>'
            f'<td style="padding:10px 0;color:#222;font-weight:600;'
            f'border-bottom:1px solid #f0f0f0;">{valor or "—"}</td>'
            f'</tr>'
        )

    @classmethod
    def _enviar_notificacion_interna(cls, servidores, datos):
        """Crea notificaciones internas en Tryton para los servidores."""
        pool = Pool()
        try:
            User = pool.get('res.user')
            Notification = pool.get('ir.message')
        except KeyError:
            return

        titulo = (
            f"[{datos['semaforo'].upper()}] "
            f"Contrato {datos['numero_contrato']} — "
            f"{datos['dias_restantes']} días restantes"
        )
        cuerpo = (
            f"Resolución: {datos['numero_resolucion']} | "
            f"Proveedor: {datos['proveedor']} | "
            f"Firma límite: {datos['fecha_maxima_firma']}"
        )

        emails = [s.email for s in servidores if s.email]
        if not emails:
            return

        usuarios = User.search([('email', 'in', emails)])
        for usuario in usuarios:
            Notification.create([{
                'title': titulo,
                'body': cuerpo,
                'recipients': [('add', [usuario.id])],
            }])
