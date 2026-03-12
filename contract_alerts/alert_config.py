from trytond.model import ModelSQL, ModelView, fields


class AlertConfig(ModelSQL, ModelView):
    "Alert Configuration"
    __name__ = 'contract_alerts.alert_config'

    color = fields.Selection([
            ('verde', 'Verde'),
            ('ambar', 'Ambar'),
            ('rojo', 'Rojo'),
            ('negro', 'Negro'),
            ], "Color Semaforo", required=True)
    active = fields.Boolean("Activo")
    frequency = fields.Selection([
            ('daily', 'Diario'),
            ('weekly', 'Semanal'),
            ('once', 'Una vez'),
            ], "Frecuencia", required=True)
    email_enabled = fields.Boolean("Enviar Email")
    internal_enabled = fields.Boolean("Notificacion Interna")
    recipients = fields.Text("Destinatarios por Defecto")
