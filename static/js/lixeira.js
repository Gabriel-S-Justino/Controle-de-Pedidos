const csrfMeta = document.querySelector('meta[name="csrf-token"]');

if (!csrfMeta) {
    throw new Error("Meta tag do CSRF não encontrada.");
}

const csrfToken = csrfMeta.content;

async function restaurarPedido(id, botao) {

    if (!confirm("Deseja restaurar este pedido?")) {
        return;
    }

    if (botao.disabled) {
        return;
    }
    botao.disabled = true;

    try {

        const response = await fetch(`/restaurar/${id}`, {
			method: "POST",
			headers: {
				"X-CSRF-Token": csrfToken
				}
		});

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        if (data.success) {
            // Referência direta ao elemento que disparou o evento —
            // elimina a ambiguidade de buscar por substring no onclick.
            botao.closest("tr").remove();
            if (!document.querySelector(".table-wrapper tbody tr")) {
                const wrapper = document.querySelector(".table-wrapper");
                const vazio = document.createElement("div"); vazio.className = "empty-state";
                vazio.innerHTML = "<strong>A lixeira está vazia</strong><span>Pedidos removidos aparecerão aqui e poderão ser restaurados.</span>";
                wrapper.replaceWith(vazio);
            }
            return;
        }

        mostrarErroRestauracao(botao);
        botao.disabled = false;

    } catch (e) {
        mostrarErroRestauracao(botao);
        botao.disabled = false;
    }

}
function mostrarErroRestauracao(botao) {
    let aviso = document.getElementById("aviso-restauracao");
    if (!aviso) { aviso = document.createElement("div"); aviso.id = "aviso-restauracao"; aviso.className = "interaction-notice"; aviso.setAttribute("role", "alert"); document.querySelector(".trash-shell .card").prepend(aviso); }
    aviso.textContent = "Não foi possível restaurar o pedido. Confira sua conexão e tente novamente.";
    botao.focus();
}
