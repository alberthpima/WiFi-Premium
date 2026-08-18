const form = document.getElementById("form-busca");
const campo = document.getElementById("q");
const resultado = document.getElementById("resultado");

async function buscar(evento) {
  evento.preventDefault();
  const q = campo.value.trim();
  if (!q) return;

  resultado.innerHTML = '<p class="vazio">Buscando…</p>';
  try {
    const resposta = await fetch(`/buscar?q=${encodeURIComponent(q)}`);
    resultado.innerHTML = await resposta.text();
  } catch (erro) {
    resultado.innerHTML = '<p class="erro">Falha ao consultar o painel. Tente novamente.</p>';
  }
}

form.addEventListener("submit", buscar);
