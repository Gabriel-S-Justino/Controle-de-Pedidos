const csrfMeta = document.querySelector('meta[name="csrf-token"]');
if (!csrfMeta) throw new Error("Meta tag do CSRF não encontrada.");
const csrfToken = csrfMeta.content;

let modalTrigger = null;
const fechamentoModal = new WeakMap();
const duracaoSaidaModal = 170;
function abrirModal(modalId) {
    const modal = document.getElementById(modalId);
    if (!modal) return;
    clearTimeout(fechamentoModal.get(modal));
    fechamentoModal.delete(modal);
    modal.classList.remove("modal-saindo");
    modal.inert = false;
    modalTrigger = document.activeElement;
    modal.style.display = "flex";
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
    modal.querySelector("button, input, select, textarea, a[href]")?.focus();
}

function fecharModal(modalId) {
    const modal = document.getElementById(modalId);
    if (!modal || modal.getAttribute("aria-hidden") === "true") return;
    modal.setAttribute("aria-hidden", "true");
    modal.inert = true;
    modal.classList.add("modal-saindo");
    if (!document.querySelector('.modal[aria-hidden="false"]')) document.body.classList.remove("modal-open");
    if (modalTrigger && document.contains(modalTrigger)) modalTrigger.focus();
    const semMovimento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (semMovimento) {
        modal.style.display = "none";
        modal.classList.remove("modal-saindo");
    } else {
        const timer = setTimeout(() => {
            modal.style.display = "none";
            modal.classList.remove("modal-saindo");
            fechamentoModal.delete(modal);
        }, duracaoSaidaModal);
        fechamentoModal.set(modal, timer);
    }
}

function abrirModalNovo() {
    const form = document.getElementById("formNovo");
    if (form) { form.reset(); limparEstadoFormulario(form); }
    calcularPercentualFrete("valor_nota_novo", "valor_frete_novo", "percentual_frete_novo");
    abrirModal("modalPedidoNovo");
    document.getElementById("numero_pedido_novo")?.focus();
}

function esc(value) {
    const div = document.createElement("div");
    div.textContent = value ?? "";
    return div.innerHTML;
}

function formatMoney(value) {
    const n = Number(value || 0);
    return n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function statusLabel(pedido) {
    if (Number(pedido.entregue) === 1) return ["Entregue", "entregue"];
    const previsao = parseDate(pedido.previsao_chegada);
    if (previsao) {
        const hoje = new Date();
        const diff = Math.round((Date.UTC(previsao.getFullYear(), previsao.getMonth(), previsao.getDate()) - Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate())) / 86400000);
        if (diff < 0) return ["Atrasado", "atrasado"];
        if (diff <= 3) return ["Próximo do prazo", "proximo"];
    }
    if (pedido.data_embarque) return ["Em trânsito", "transito"];
    const dataPedido = parseDate(pedido.data_pedido);
    const hoje = new Date();
    if (dataPedido && dataPedido.toDateString() === hoje.toDateString()) return ["Novo", "novo"];
    return ["Aguardando envio", "aguardando"];
}

function parseDate(value) {
    if (!value) return null;
    const parts = String(value).split("-");
    if (parts.length !== 3) return null;
    const date = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    return Number.isNaN(date.getTime()) ? null : date;
}

function formatarData(value) {
    if (!value) return "";
    const iso = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (iso) return `${iso[3]}-${iso[2]}-${iso[1]}`;
    return String(value).replace(/^(\d{2})\/(\d{2})\/(\d{4})$/, "$1-$2-$3");
}
function formatarHistorico(value) {
    return String(value || "").replace(/(^|\n)(\d{2})\/(\d{2})\/(\d{4})(?=\s*>>)/g, "$1$2-$3-$4");
}
async function visualizarPedido(id) {
    const modal = document.getElementById("modalVisualizar");
    const content = document.getElementById("visualizarConteudo");
    const anexoBtnReset = document.getElementById("btnVisualizarAnexo");
    if (anexoBtnReset) {
        anexoBtnReset.style.display = "none";
        anexoBtnReset.onclick = null;
    }
    abrirModal("modalVisualizar");
    content.innerHTML = '<div class="loading-state">Carregando informações...</div>';
    try {
        const response = await fetch(`/pedido/${id}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (!data.success) throw new Error("Pedido não encontrado");
        const p = data.pedido;
        const [status, statusKey] = [p.status_label, p.status_key];
        document.getElementById("visualizarTitulo").textContent = `#${p.numero_pedido || p.id}`;
        const arquivoUrl = p.arquivo ? `/uploads/${encodeURI(p.arquivo)}` : null;
        const arquivo = arquivoUrl
            ? `<a class="detail-file" target="_blank" rel="noopener noreferrer" href="${arquivoUrl}">Abrir arquivo</a>`
            : '<span class="muted">Nenhum arquivo anexado</span>';
        const anexoBtn = document.getElementById("btnVisualizarAnexo");
        if (anexoBtn) {
            if (arquivoUrl) {
                anexoBtn.style.display = "";
                anexoBtn.onclick = () => window.open(arquivoUrl, "_blank", "noopener,noreferrer");
            } else {
                anexoBtn.style.display = "none";
                anexoBtn.onclick = null;
            }
        }
        content.innerHTML = `
            <div class="detail-hero">
                <div><span class="detail-caption">Situação atual</span><span class="status-badge status-${statusKey}">${esc(status)}</span></div>
                <div class="detail-hero-value"><span class="detail-caption">Valor do pedido</span><strong>${formatMoney(p.valor)}</strong></div>
            </div>
            <div class="detail-grid">
                <section class="detail-section"><h3>Identificação</h3><dl>
                    <div><dt>Fornecedor</dt><dd>${esc(p.fornecedor || "-")}</dd></div>
                    <div><dt>Vendedor</dt><dd>${esc(p.vendedor || "-")}</dd></div>
                    <div><dt>Responsável</dt><dd>${esc(p.responsavel || "-")}</dd></div>
                    <div><dt>E-mail</dt><dd>${esc(p.email || "-")}</dd></div>
                </dl></section>
                <section class="detail-section"><h3>Logística e prazo</h3><dl>
                    <div><dt>Transportadora</dt><dd>${esc(p.transportadora || "-")}</dd></div>
                    <div><dt>Tipo de frete</dt><dd>${esc(p.tipo_frete || "-")}</dd></div>
                    <div><dt>Data do pedido</dt><dd>${esc(formatarData(p.data_pedido) || "-")}</dd></div>
                    <div><dt>Previsão</dt><dd>${esc(formatarData(p.previsao_chegada) || "-")}</dd></div>
                    <div><dt>Embarque</dt><dd>${esc(formatarData(p.data_embarque) || "Ainda não embarcado")}</dd></div>
                </dl></section>
                <section class="detail-section"><h3>Financeiro</h3><dl>
                    <div><dt>Valor total</dt><dd>${formatMoney(p.valor)}</dd></div>
                    <div><dt>Valor da nota</dt><dd>${p.valor_nota == null ? "-" : formatMoney(p.valor_nota)}</dd></div>
                    <div><dt>Valor do frete</dt><dd>${p.valor_frete == null ? "-" : formatMoney(p.valor_frete)}</dd></div>
                    <div><dt>% do frete</dt><dd>${p.valor_nota > 0 && p.valor_frete != null ? ((p.valor_frete / p.valor_nota) * 100).toFixed(2).replace('.', ',') + '%' : '-'}</dd></div>
                </dl></section>
                <section class="detail-section"><h3>Documentação</h3><dl>
                    <div><dt>Nota fiscal</dt><dd>${esc(p.nota_fiscal || "-")}</dd></div>
                    <div><dt>CTE</dt><dd>${esc(p.cte || "-")}</dd></div>
                    <div><dt>Arquivo</dt><dd>${arquivo}</dd></div>
                </dl></section>
                <section class="detail-section detail-wide"><h3>Observações</h3><p class="detail-note">${esc(formatarHistorico(p.observacao) || "Nenhuma observação registrada.")}</p></section>
            </div>`;
    } catch (error) {
        console.error(error);
        content.innerHTML = '<div class="empty-state compact"><strong>Não foi possível carregar o pedido.</strong><span>Tente novamente.</span></div>';
    }
}

async function editarPedido(id) {
    try {
        const response = await fetch(`/pedido/${id}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (!data.success) throw new Error("Pedido não encontrado");
        const p = data.pedido;
        const form = document.getElementById("formEditar");
        form.reset();
        limparEstadoFormulario(form);
        const fields = ["numero_pedido", "fornecedor", "transportadora", "tipo_frete", "data_pedido", "previsao_chegada", "valor", "responsavel", "email", "vendedor", "nota_fiscal", "cte", "data_embarque", "observacao", "valor_nota", "valor_frete"];
        fields.forEach(name => {
            const field = document.getElementById(name);
            if (field) field.value = name === "observacao" ? formatarHistorico(p[name]) : field.hasAttribute("data-date-field") ? formatarData(p[name]) : (p[name] ?? "");
        });
        calcularPercentualFrete("valor_nota", "valor_frete", "percentual_frete");
        document.getElementById("formEditar").action = `/editar/${id}`;
        abrirModal("modalEditar");
        document.getElementById("fornecedor")?.focus();
    } catch (error) {
        console.error(error);
        mostrarAviso("Não foi possível carregar o pedido. Confira sua conexão e tente novamente.");
    }
}

async function toggleEntrega(id, checkbox) {
    const anterior = !checkbox.checked;
    checkbox.disabled = true;
    try {
        const response = await fetch(`/entregar/${id}`, { method: "POST", headers: { "X-CSRF-Token": csrfToken } });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (!data.success) { checkbox.checked = anterior; mostrarAviso("Não foi possível atualizar a entrega. Tente novamente.", checkbox); return; }
        location.reload();
    } catch (error) {
        console.error(error);
        checkbox.checked = anterior;
        mostrarAviso("Erro de comunicação. Confira sua conexão e tente novamente.");
    } finally { checkbox.disabled = false; }
}

async function apagarPedido(id, botao) {
    if (!confirm("Deseja mover este pedido para a lixeira?")) return;
    if (botao.disabled) return;
    botao.disabled = true;
    try {
        const response = await fetch(`/apagar/${id}`, { method: "POST", headers: { "X-CSRF-Token": csrfToken } });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (!data.success) { mostrarAviso("Não foi possível mover o pedido para a lixeira. Tente novamente.", botao); botao.disabled = false; return; }
        location.reload();
    } catch (error) {
        console.error(error);
        botao.disabled = false;
        mostrarAviso("Erro de comunicação. Confira sua conexão e tente novamente.");
    }
}

function converterParaNumero(valor) {
    if (!valor) return 0;
    valor = String(valor).trim();
    if (valor.includes(",") && valor.includes(".")) valor = valor.replace(/\./g, "").replace(",", ".");
    else if (valor.includes(",")) valor = valor.replace(",", ".");
    else if (/^\d{1,3}(\.\d{3})+$/.test(valor)) valor = valor.replace(/\./g, "");
    const numero = parseFloat(valor);
    return Number.isNaN(numero) ? 0 : numero;
}

function calcularPercentualFrete(valorNotaId, freteId, percentualId) {
    const nota = document.getElementById(valorNotaId);
    const frete = document.getElementById(freteId);
    const percentual = document.getElementById(percentualId);
    if (!nota || !frete || !percentual) return;
    const valorNota = converterParaNumero(nota.value);
    const valorFrete = converterParaNumero(frete.value);
    const resultado = valorNota > 0 ? (valorFrete / valorNota) * 100 : 0;
    percentual.value = `${resultado.toFixed(2).replace('.', ',')}%`;
}

document.getElementById("formEditar")?.addEventListener("submit", async function (e) {
    e.preventDefault();
    const form = this;
    const submit = form.querySelector('button[type="submit"]');
    submit.disabled = true;
    submit.textContent = "Salvando...";
    try {
        const response = await fetch(form.action, { method: "POST", headers: { "X-CSRF-Token": csrfToken }, body: new FormData(form) });
        const data = await response.json();
        if (!response.ok || !data.success) { mostrarErroFormulario(form, data.error || "Não foi possível atualizar o pedido. Confira os dados e tente novamente."); return; }
        fecharModal("modalEditar");
        location.reload();
    } catch (error) {
        console.error(error);
        mostrarErroFormulario(form, "Não foi possível salvar. Confira sua conexão e tente novamente.");
    } finally {
        submit.disabled = false;
        submit.textContent = "Salvar alterações";
    }
});

document.addEventListener("click", event => {
    const target = event.target;
    if (target.classList.contains("modal")) fecharModal(target.id);
});

document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
        document.querySelectorAll('.modal[aria-hidden="false"]').forEach(modal => fecharModal(modal.id));
    }
});
// Mantém a navegação por teclado dentro do diálogo aberto.
document.addEventListener("keydown", event => {
    if (event.key !== "Tab") return;
    const modal = document.querySelector('.modal[aria-hidden="false"]');
    if (!modal) return;
    const items = [...modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex="0"]')].filter(el => el.offsetParent !== null);
    if (!items.length) return;
    if (event.shiftKey && document.activeElement === items[0]) { event.preventDefault(); items[items.length - 1].focus(); }
    else if (!event.shiftKey && document.activeElement === items[items.length - 1]) { event.preventDefault(); items[0].focus(); }
});
const paramsInicio = new URLSearchParams(location.search);
if (paramsInicio.get("novo") === "1") abrirModalNovo();
const pedidoInicial = paramsInicio.get("abrir");
if (/^[1-9]\d*$/.test(pedidoInicial || "")) visualizarPedido(Number(pedidoInicial));
if (paramsInicio.has("novo") || paramsInicio.has("abrir")) {
    const url = new URL(location.href); url.searchParams.delete("novo"); url.searchParams.delete("abrir"); history.replaceState(null, "", url);
}
function limparEstadoFormulario(form) {
    form.querySelectorAll(".field-error").forEach(el => el.remove());
    form.querySelectorAll("[aria-invalid]").forEach(el => { el.removeAttribute("aria-invalid"); el.removeAttribute("aria-describedby"); });
    form.querySelectorAll("input,select,textarea").forEach(el => el.setCustomValidity(""));
    const feedback = form.querySelector(".form-feedback"); if (feedback) { feedback.hidden = true; feedback.textContent = ""; }
}
document.getElementById("formNovo")?.addEventListener("submit", async function(event) {
    event.preventDefault();
    const form = this, submit = form.querySelector('[type="submit"]');
    submit.disabled = true; submit.textContent = "Salvando...";
    try {
        const response = await fetch(form.action, {method:"POST", headers:{"X-CSRF-Token":csrfToken, "X-Requested-With":"XMLHttpRequest"}, body:new FormData(form)});
        const data = await response.json();
        if (!response.ok || !data.success) { mostrarErroFormulario(form, data.error || "Não foi possível salvar o pedido."); return; }
        location.reload();
    } catch (_) { mostrarErroFormulario(form, "Não foi possível salvar. Confira sua conexão e tente novamente."); }
    finally { submit.disabled = false; submit.textContent = "Salvar pedido"; }
});

function mostrarAviso(mensagem, elemento) {
    let aviso = document.getElementById("aviso-interacao");
    if (!aviso) { aviso = document.createElement("div"); aviso.id = "aviso-interacao"; aviso.className = "interaction-notice"; aviso.setAttribute("role", "alert"); document.querySelector(".workspace")?.prepend(aviso); }
    aviso.textContent = mensagem;
    if (elemento) elemento.focus();
}
function mostrarErroFormulario(form, mensagem) {
    const aviso = form.querySelector(".form-feedback");
    if (aviso) { aviso.hidden = false; aviso.textContent = mensagem; aviso.tabIndex = -1; aviso.focus(); }
}
document.querySelectorAll("#formNovo, #formEditar").forEach(form => {
    form.addEventListener("invalid", event => {
        const field = event.target;
        field.setAttribute("aria-invalid", "true");
        let message = field.parentElement.querySelector(".field-error");
        if (!message) { message = document.createElement("small"); message.className = "field-error"; message.id = field.id + "-erro"; field.parentElement.appendChild(message); }
        message.textContent = field.validationMessage;
        field.setAttribute("aria-describedby", message.id);
    }, true);
    form.addEventListener("input", event => {
        const field = event.target;
        if (field.validity && field.validity.valid) { field.removeAttribute("aria-invalid"); const message = field.parentElement.querySelector(".field-error"); if (message) message.remove(); field.removeAttribute("aria-describedby"); }
    });
});
// Valida datas de calendário e mantém o formato de apresentação explícito.
document.querySelectorAll('#formNovo, #formEditar').forEach(form => {
    const inicio = form.querySelector('[name="data_pedido"]');
    const previsao = form.querySelector('[name="previsao_chegada"]');
    const campos = [...form.querySelectorAll('[data-date-field]')];
    function parseData(value) {
        const match = /^(\d{2})-(\d{2})-(\d{4})$/.exec(value);
        if (!match) return null;
        const day = +match[1], month = +match[2], year = +match[3];
        const date = new Date(0); date.setUTCFullYear(year, month - 1, day); date.setUTCHours(0,0,0,0);
        return year >= 1 && date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? date : null;
    }
    function validarDatas() {
        campos.forEach(field => field.setCustomValidity(field.value && !parseData(field.value) ? 'Informe uma data válida no formato dd-mm-aaaa.' : ''));
        const start = parseData(inicio.value), end = parseData(previsao.value);
        if (start && end && end < start) previsao.setCustomValidity('A previsão deve ser igual ou posterior à data do pedido.');
    }
    campos.forEach(field => field.addEventListener('input', validarDatas));
    form.addEventListener('submit', validarDatas);
});
