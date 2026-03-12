from trytond.model import ModelSQL, ModelView, fields
from trytond.pool import Pool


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
        """Envia email de alerta a los servidores indicados."""
        from trytond.sendmail import sendmail_transactional
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        destinatarios = [s.email for s in servidores if s.email]
        if not destinatarios:
            return

        asunto = (
            f"[ALERTA {datos['semaforo'].upper()}] "
            f"Contrato {datos['numero_contrato']} — "
            f"{datos['dias_restantes']} dias restantes"
        )
        cuerpo = (
            f"Estimado/a,\n\n"
            f"El siguiente contrato requiere atención:\n\n"
            f"  Resolución N°:    {datos['numero_resolucion']}\n"
            f"  Contrato N°:      {datos['numero_contrato']}\n"
            f"  Objeto:           {datos['objeto']}\n"
            f"  Proveedor:        {datos['proveedor']}\n"
            f"  Valor:            {datos['valor']}\n"
            f"  Fecha máx. firma: {datos['fecha_maxima_firma']}\n"
            f"  Días restantes:   {datos['dias_restantes']}\n"
            f"  Semáforo:         {datos['semaforo'].upper()}\n\n"
            f"Por favor gestione la firma del contrato a la brevedad.\n\n"
            f"— Mensaje automático, no responder."
        )

        msg = MIMEMultipart()
        msg['Subject'] = asunto
        msg['To'] = ', '.join(destinatarios)
        msg.attach(MIMEText(cuerpo, 'plain', 'utf-8'))

        sendmail_transactional(
            'alertas@sistema.local', destinatarios, msg)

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
