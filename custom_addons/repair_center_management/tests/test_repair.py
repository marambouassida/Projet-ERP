from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestRepair(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner = self.env['res.partner'].create({'name': 'Test'})
        self.device = self.env['repair.device'].create({
            'partner_id': self.partner.id, 'brand': 'Dell', 'serial_number': 'T-1'})

    def _ticket(self):
        return self.env['repair.ticket'].create({
            'partner_id': self.partner.id, 'device_id': self.device.id,
            'description': 'Ne démarre pas'})

    def test_sequence(self):
        self.assertTrue(self._ticket().name.startswith('REP/'))

    def test_warranty_on_delivery(self):
        t = self._ticket()
        t.action_deliver()
        self.assertEqual(len(t.warranty_ids), 1)
        self.assertTrue(t.warranty_ids.is_active)

    def test_quote(self):
        t = self._ticket()
        t.labor_hours = 2
        t.action_create_quote()
        self.assertTrue(t.sale_order_id)
        self.assertEqual(t.state, 'waiting_validation')