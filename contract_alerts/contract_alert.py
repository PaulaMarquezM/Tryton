from trytond.model import ModelSQL, ModelView, fields


class ContractAlert(ModelSQL, ModelView):
    "Contract Alert History"
    __name__ = 'contract_alerts.contract_alert'

    # Reference to existing contract model.
    # NOTE: The string 'contract' must match the __name__ of the existing
    # contract model in the system (e.g. 'company.contract' or similar).
    # Update this value to match the actual model name before installation.
    contract = fields.Many2One(
        'contract', "Contrato", required=True)
    alert_type = fields.Selection([
            ('verde', 'Verde'),
            ('ambar', 'Ambar'),
            ('rojo', 'Rojo'),
            ('negro', 'Negro'),
            ], "Tipo Alerta", required=True)
    alert_date = fields.DateTime("Fecha Alerta", required=True)
    dias_restantes = fields.Integer("Dias Restantes")
    fecha_maxima_firma = fields.Date("Fecha Maxima Firma")
    numero_contrato = fields.Char("Numero Contrato")
    objeto_contrato = fields.Char("Objeto Contrato")
    proveedor = fields.Char("Proveedor")
    recipients = fields.Text("Destinatarios")
    channel = fields.Selection([
            ('email', 'Email'),
            ('internal', 'Interna'),
            ('both', 'Ambos'),
            ], "Canal")
