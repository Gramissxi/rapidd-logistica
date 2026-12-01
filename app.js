const get = (id) => document.getElementById(id);
const result = get("result");
const options = get("options");
const date = get("date");
const quoteStatus = get("quote-status");
const calculate = get("calculate");
const manualQuote = get("manual-quote");
const currency = new Intl.NumberFormat("es-AR", {
  style: "currency", currency: "ARS", maximumFractionDigits: 0,
});
let activeRoute;

async function api(path, params, signal) {
  const response = await fetch(`/api/${path}?${new URLSearchParams(params)}`, { signal });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function addressField(id) {
  const input = get(id);
  const feedback = get(`${id}-status`);
  const list = get(`${id}-suggestions`);
  let selected;
  let lookup;
  let timer;
  let showSuggestions = false;
  let needsHelp = false;

  input.addEventListener("input", () => {
    selected = undefined;
    needsHelp = false;
    updateManualQuote();
    list.hidden = true;
    list.replaceChildren();
    showSuggestions = true;
    clearTimeout(timer);
    lookup?.abort();
    activeRoute?.abort();
    calculate.disabled = false;
    result.hidden = true;
    quoteStatus.textContent = "";
    const query = input.value.trim();
    if (query.length < 3) {
      feedback.textContent = query ? "Escribí al menos 3 caracteres de la calle." : "";
      return;
    }

    feedback.textContent = "Buscando direcciones…";
    lookup = new AbortController();
    const { signal } = lookup;
    timer = setTimeout(async () => {
      try {
        const { addresses, demo } = await api("addresses", { q: query }, signal);
        if (signal.aborted) return;
        list.replaceChildren();
        for (const address of addresses) {
          const item = document.createElement("li");
          const button = document.createElement("button");
          button.type = "button";
          const [primary, ...parts] = address.label.split(", ");
          button.textContent = primary;
          if (parts.length) {
            const area = document.createElement("span");
            area.className = "suggestion-area";
            area.textContent = parts.join(", ");
            button.append(area);
          }
          button.addEventListener("click", () => {
            if (address.kind === "street") {
              const street = address.street + " ";
              input.value = street + ", " + address.area;
              list.replaceChildren();
              list.hidden = true;
              feedback.textContent = "Agregá la altura antes de la coma.";
              input.focus();
              input.setSelectionRange(street.length, street.length);
              return;
            }
            selected = address;
            input.value = address.label;
            list.hidden = true;
            feedback.textContent = "Dirección seleccionada.";
            input.focus();
          });
          item.append(button);
          list.append(item);
        }
        list.hidden = !showSuggestions || !addresses.length;
        needsHelp = !addresses.length;
        updateManualQuote();
        feedback.textContent = addresses.length
          ? "Elegí una calle o una dirección con altura."
          : demo
            ? "El modo de prueba solo busca ejemplos. Probá «zelarra» o «rafael obligado»."
            : "Sin coincidencias. Escribí calle y altura, seguidas de una coma y la localidad.";
      } catch (error) {
        if (signal.aborted) return;
        feedback.textContent = error.message;
        needsHelp = true;
        updateManualQuote();
      }
    }, 400);
  });

  input.addEventListener("focus", () => {
    showSuggestions = true;
    list.hidden = Boolean(selected) || !list.children.length;
  });
  input.parentElement.addEventListener("focusout", (event) => {
    if (input.parentElement.contains(event.relatedTarget)) return;
    showSuggestions = false;
    list.hidden = true;
  });
  input.parentElement.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || list.hidden) return;
    input.focus();
    showSuggestions = false;
    list.hidden = true;
  });

  return { input, selected: () => selected, needsHelp: () => needsHelp };
}

const origin = addressField("origin");
const destination = addressField("destination");

function updateManualQuote(show = false) {
  manualQuote.hidden = !(show || origin.needsHelp() || destination.needsHelp());
}

api("mode", {}).then(({ demo }) => {
  if (demo) {
    get("demo-note").hidden = false;
  } else {
    get("attribution").hidden = false;
  }
}).catch(() => {
  quoteStatus.textContent = "Abrí esta página desde el servidor local indicado en el README.";
});

function contact(message) {
  if (rapidd.whatsapp) {
    const url = new URL("https://wa.me/" + rapidd.whatsapp);
    url.searchParams.set("text", message);
    window.open(url.href, "_blank", "noopener,noreferrer");
    return;
  }
  get("message").value = message;
  get("preview").showModal();
}

get("quote").addEventListener("submit", async (event) => {
  event.preventDefault();
  const from = origin.selected();
  const to = destination.selected();
  if (!from || !to) {
    quoteStatus.textContent = "Elegí una sugerencia con calle y altura para cada dirección.";
    updateManualQuote(true);
    (from ? destination : origin).input.focus();
    return;
  }
  if (from.lat === to.lat && from.lon === to.lon) {
    quoteStatus.textContent = "Elegí direcciones distintas para el retiro y la entrega.";
    destination.input.focus();
    return;
  }

  updateManualQuote();
  calculate.disabled = true;
  quoteStatus.textContent = "Calculando el recorrido…";
  result.hidden = true;
  activeRoute = new AbortController();
  const { signal } = activeRoute;
  let route;
  try {
    route = await api("route", {
      origin: `${from.lat},${from.lon}`,
      destination: `${to.lat},${to.lon}`,
    }, signal);
  } catch (error) {
    if (!signal.aborted) {
      quoteStatus.textContent = error.message;
      updateManualQuote(true);
    }
    return;
  } finally {
    if (!signal.aborted) calculate.disabled = false;
  }
  if (signal.aborted) return;
  const { km, demo } = route;
  const distance = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 2 }).format(km);
  get("distance").textContent = `${distance} km · ${demo ? "Distancia de prueba" : "Distancia estimada por ruta"}`;
  quoteStatus.textContent = "Ya podés comparar las dos modalidades.";
  options.replaceChildren();
  for (const service of rapidd.services) {
    const price = currency.format(service.base + service.perKm * km);
    const item = document.createElement("article");
    item.className = "option";
    const details = document.createElement("div");
    const title = document.createElement("h3");
    title.textContent = service.name;
    const amount = document.createElement("p");
    amount.className = "price";
    amount.textContent = price;
    const days = document.createElement("p");
    days.className = "small";
    days.textContent = service.days;
    details.append(title, amount, days);
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Solicitar envío";
    button.setAttribute("aria-label", `Solicitar envío · ${service.name}`);
    button.addEventListener("click", () => {
      const preferredDate = date.value.split("-").reverse().join("/");
      const message = [
        "Hola, Rapidd. Quiero consultar por este envío:",
        `Retiro: ${from.label}`,
        `Entrega: ${to.label}`,
        `Modalidad: ${service.name}`,
        `Estimación de prueba: ${price} (${distance} km)`,
      ];
      if (preferredDate) message.push(`Fecha de retiro preferida: ${preferredDate}`);
      contact(message.join("\n"));
    });
    item.append(details, button);
    options.append(item);
  }
  result.hidden = false;
});

get("manual-contact").addEventListener("click", () => {
  const message = ["Hola, Rapidd. Quiero pedir una cotización de envío."];
  for (const [label, field] of [["Retiro", origin], ["Entrega", destination]]) {
    const address = field.input.value.trim();
    if (address) message.push(`${label}: ${address}`);
  }
  contact(message.join("\n"));
});

get("contact").addEventListener("click", () => contact("Hola, Rapidd. Quiero consultar por sus servicios de entrega."));
get("business").addEventListener("click", () => contact("Hola, Rapidd. Quiero consultar por entregas recurrentes para mi negocio."));
