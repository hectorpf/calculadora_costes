<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{id}} · Presupuesto</title>
<style>
body{font:15px/1.5 'Segoe UI',Arial,sans-serif;color:#243049;background:#f4f6fb;margin:0}
main{max-width:940px;margin:35px auto;background:white;padding:44px;border:1px solid #e1e6ef;border-radius:14px}
header{display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid #3155a6;padding-bottom:24px}
img{width:180px;height:auto}h1{font-size:26px;color:#3155a6;margin:0}small{display:block;color:#6c7890}
.context{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin:28px 0}.context strong{display:block}
table{width:100%;border-collapse:collapse}th{background:#eef2fa;color:#3155a6;font-size:13px}th,td{padding:13px 10px;text-align:right;border-bottom:1px solid #e9edf4}th:first-child,td:first-child{text-align:left}
.totals{max-width:370px;margin:25px 0 0 auto}.totals p{display:flex;justify-content:space-between;margin:9px 0}.total{padding:16px;background:#3155a6;color:white;font-size:22px;border-radius:8px}
.notice{font-size:13px;color:#6c7890;margin-top:30px}@media print{body{background:white}main{border:0;margin:0;padding:24px;border-radius:0}.total{background:white;color:#3155a6;border-top:2px solid #3155a6}}
</style></head><body><main>
<header><img src="data:image/png;base64,{{logo}}" alt="BJC DOVIER SL"><div><h1>Resumen del presupuesto</h1><small>{{id}} · {{date}}</small></div></header>
<section class="context"><div><small>Cliente</small><strong>{{customer}}</strong></div><div><small>Trabajo</small><strong>{{title}}</strong></div></section>
<table><thead><tr><th>Servicio</th><th>Cantidad</th><th>Preparación</th><th>Coste/unidad</th><th>Coste total</th></tr></thead><tbody>{{rows}}</tbody></table>
<section class="totals"><p><span>Costes de preparación</span><span>{{fixed_total}}</span></p><p><span>Costes variables</span><span>{{variable_total}}</span></p><p><strong>Coste total</strong><strong>{{base_cost}}</strong></p><p><span>Beneficio ({{percent}} % {{mode}})</span><span>{{benefit_amount}}</span></p><p class="total"><span>Precio sin IVA</span><strong>{{final_price}}</strong></p></section>
<p class="notice"><strong>Uso interno de la empresa.</strong> Contiene costes y beneficio. Para entregar una oferta, utiliza «PDF para el cliente».</p>
</main></body></html>
