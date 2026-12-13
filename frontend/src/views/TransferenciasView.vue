<script setup>
import { onMounted, ref, watch } from "vue";
import { api } from "@/api";
import { usd } from "@/ejecuciones";

const saldo = ref(null);
const transferencias = ref([]);
const destinatario = ref("");
const montoUsd = ref("");
const concepto = ref("");
const cargando = ref(true);
const enviando = ref(false);
const error = ref("");
const errorFormulario = ref("");
const confirmacion = ref("");
// Se conserva mientras no cambie el formulario, para que un reintento no duplique el envío.
let clave = null;
watch([destinatario, montoUsd, concepto], () => { clave = null; });

const fechaHora = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
});

function nuevaClave() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
}

function convertirMonto(importe) {
  const partes = /^(0|[1-9]\d*)(?:\.(\d{1,2}))?$/.exec(String(importe).trim());
  if (!partes) throw new Error("Indica un monto en USD con hasta dos decimales.");
  const centavos = BigInt(partes[1]) * 100n + BigInt((partes[2] ?? "").padEnd(2, "0") || "0");
  if (centavos <= 0n) throw new Error("El monto debe ser mayor que cero.");
  if (centavos > 18446744073709551615n) throw new Error("El monto excede el máximo permitido.");
  return centavos.toString();
}

async function cargar() {
  cargando.value = true;
  error.value = "";
  try {
    const datos = await api("/web/transferencias");
    saldo.value = datos.saldo_disponible_centavos;
    transferencias.value = datos.transferencias;
  } catch (e) {
    error.value = e.message;
  } finally {
    cargando.value = false;
  }
}

async function enviar() {
  if (enviando.value) return;
  errorFormulario.value = "";
  confirmacion.value = "";
  const correo = destinatario.value.trim();
  let centavos;
  try {
    centavos = convertirMonto(montoUsd.value);
  } catch (e) {
    errorFormulario.value = e.message;
    return;
  }
  if (!window.confirm(`¿Transferir ${usd(centavos)} a ${correo}? No se puede deshacer.`)) return;
  clave ??= nuevaClave();
  enviando.value = true;
  try {
    await api("/web/transferencias", {
      metodo: "POST",
      cuerpo: { destinatario: correo, monto_centavos: centavos, concepto: concepto.value.trim() },
      encabezados: { "Idempotency-Key": clave },
    });
    confirmacion.value = `Transferiste ${usd(centavos)} a ${correo}.`;
    destinatario.value = "";
    montoUsd.value = "";
    concepto.value = "";
    await cargar();
  } catch (e) {
    errorFormulario.value = e.message;
  } finally {
    enviando.value = false;
  }
}

onMounted(cargar);
</script>

<template>
  <h1>Transferencias de crédito</h1>
  <p v-if="saldo !== null">Saldo disponible: <strong>{{ usd(saldo) }}</strong></p>
  <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>

  <section class="card mb-4" aria-labelledby="nueva-transferencia">
    <div class="card-body">
      <h2 id="nueva-transferencia" class="h4">Enviar crédito</h2>
      <form @submit.prevent="enviar">
        <div class="row g-3">
          <div class="col-md-8">
            <label for="destinatario" class="form-label">Correo del destinatario</label>
            <input id="destinatario" v-model="destinatario" class="form-control" type="email"
                   maxlength="254" autocomplete="off" required :disabled="enviando">
          </div>
          <div class="col-md-4">
            <label for="monto" class="form-label">Monto (USD)</label>
            <input id="monto" v-model="montoUsd" class="form-control" type="text"
                   inputmode="decimal" maxlength="21" required :disabled="enviando">
          </div>
          <div class="col-12">
            <label for="concepto" class="form-label">Concepto (opcional)</label>
            <input id="concepto" v-model="concepto" class="form-control" type="text"
                   maxlength="140" :disabled="enviando">
          </div>
        </div>
        <p v-if="errorFormulario" class="alert alert-danger mt-3" role="alert">{{ errorFormulario }}</p>
        <p v-if="confirmacion" class="alert alert-success mt-3" role="status">{{ confirmacion }}</p>
        <button class="btn btn-dark mt-3" :disabled="enviando">
          {{ enviando ? "Enviando…" : "Transferir" }}
        </button>
      </form>
    </div>
  </section>

  <h2 class="h4">Mis transferencias</h2>
  <p v-if="cargando" role="status">Cargando transferencias…</p>
  <p v-else-if="!transferencias.length">Todavía no tienes transferencias.</p>
  <div v-else class="table-responsive">
    <table class="table align-middle">
      <thead>
        <tr>
          <th scope="col">Fecha (UTC)</th>
          <th scope="col">Sentido</th>
          <th scope="col">Cuenta</th>
          <th scope="col">Concepto</th>
          <th scope="col" class="text-end">Monto</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="fila in transferencias" :key="fila.id">
          <td>{{ fechaHora.format(new Date(fila.creada_en)) }}</td>
          <td>{{ fila.sentido === "enviada" ? "Enviada" : "Recibida" }}</td>
          <td>{{ fila.contraparte_nombre }}<br><small>{{ fila.contraparte_email }}</small></td>
          <td class="concepto">{{ fila.concepto ?? "—" }}</td>
          <td class="text-end text-nowrap">
            {{ fila.sentido === "enviada" ? "−" : "+" }} {{ usd(fila.monto_centavos) }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.concepto { max-width: 20rem; overflow-wrap: anywhere; }
</style>
