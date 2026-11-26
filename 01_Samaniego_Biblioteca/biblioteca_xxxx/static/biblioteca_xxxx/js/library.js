(() => {
  const app = document.getElementById("library-app");
  if (!app) return;

  const content = document.getElementById("app-content");
  const message = document.getElementById("app-message");
  const page = app.dataset.page;
  const username = app.dataset.username;
  const favoritesKey = `biblioteca:favoritos:${username}`;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function showMessage(text, kind) {
    message.textContent = text;
    message.className = text ? `message message-${kind || "info"}` : "message";
  }

  function csrfToken() {
    const input = document.querySelector(
      "#csrf-form input[name=csrfmiddlewaretoken]"
    );
    return input ? input.value : "";
  }

  function errorText(data, fallback) {
    if (!data) return fallback;
    if (typeof data === "string") return data;
    if (Array.isArray(data)) return data.map(String).join(" ");
    if (typeof data === "object") {
      return Object.entries(data)
        .map(([field, value]) => {
          const text = Array.isArray(value) ? value.join(" ") : String(value);
          return field === "detail" || field === "non_field_errors"
            ? text
            : `${field}: ${text}`;
        })
        .join(" ");
    }
    return fallback;
  }

  async function api(path, options) {
    const request = options || {};
    const headers = new Headers(request.headers || {});
    headers.set("Accept", "application/json");
    if (request.body) headers.set("Content-Type", "application/json");
    if (!["GET", "HEAD", "OPTIONS"].includes(request.method || "GET")) {
      headers.set("X-CSRFToken", csrfToken());
    }

    const response = await fetch(path, {
      ...request,
      headers,
      credentials: "same-origin",
    });
    if (response.status === 204) return null;

    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await response.json()
      : await response.text();
    if (!response.ok) {
      throw new Error(errorText(data, `Error HTTP ${response.status}`));
    }
    return data;
  }

  function readFavorites() {
    const stored = JSON.parse(localStorage.getItem(favoritesKey) || "[]");
    return Array.isArray(stored)
      ? stored.map(Number).filter((id) => Number.isInteger(id) && id > 0)
      : [];
  }

  function saveFavorites(ids) {
    localStorage.setItem(favoritesKey, JSON.stringify(ids));
  }

  function toggleFavorite(book) {
    const ids = readFavorites();
    const isSaved = ids.includes(book.id);
    saveFavorites(
      isSaved ? ids.filter((id) => id !== book.id) : [...ids, book.id]
    );
    showMessage(
      isSaved ? "Libro retirado de favoritos." : "Libro agregado a favoritos.",
      "success"
    );
    return !isSaved;
  }

  function favoriteButton(book, onChange) {
    const saved = readFavorites().includes(book.id);
    const button = element(
      "button",
      saved ? "button button-outline favorite-button is-favorite" : "button button-outline favorite-button",
      saved ? "♥ Guardado" : "♡ Favorito"
    );
    button.type = "button";
    button.setAttribute("aria-pressed", String(saved));
    button.addEventListener("click", async () => {
      toggleFavorite(book);
      if (onChange) await onChange();
      else {
        button.textContent = readFavorites().includes(book.id)
          ? "♥ Guardado"
          : "♡ Favorito";
        button.classList.toggle(
          "is-favorite",
          readFavorites().includes(book.id)
        );
        button.setAttribute(
          "aria-pressed",
          String(readFavorites().includes(book.id))
        );
      }
    });
    return button;
  }

  function bookCard(book, onChange) {
    const card = element("article", "book-card");
    const cover = element("div", "book-cover", "B");
    cover.setAttribute("aria-hidden", "true");
    const details = element("div", "book-card-content");
    const category = element("span", "tag", book.categoria || "Libro");
    const title = element("a", "book-title", book.titulo);
    title.href = `/libros/${book.id}/`;
    const authorName =
      book.autor && book.autor.nombre ? book.autor.nombre : "Autor no registrado";
    const author = element("p", "muted book-author", authorName);
    const meta = element(
      "p",
      "book-meta",
      `${book.anio} · ${book.editorial || "Editorial no registrada"}`
    );
    const availability = element(
      "p",
      book.stock > 0 ? "availability available" : "availability unavailable",
      book.stock > 0 ? `Disponible · ${book.stock} ejemplar(es)` : "No disponible"
    );
    const actions = element("div", "card-actions");
    const viewLink = element("a", "button button-primary button-small", "Ver libro");
    viewLink.href = `/libros/${book.id}/`;
    actions.append(viewLink, favoriteButton(book, onChange));
    details.append(category, title, author, meta, availability, actions);
    card.append(cover, details);
    return card;
  }

  function renderEmpty(text) {
    content.replaceChildren(element("div", "empty-state", text));
  }

  function renderError(error) {
    content.replaceChildren(
      element("div", "alert", error.message || "No se pudo cargar la información.")
    );
  }

  async function loadCatalog(queryString) {
    const query = new URLSearchParams(queryString || "");
    const params = new URLSearchParams();
    for (const key of ["search", "categoria", "disponible", "anio__gte", "anio__lte"]) {
      if (query.get(key)) params.set(key, query.get(key));
    }
    if (query.get("page")) params.set("page", query.get("page"));

    const data = await api(`/api/libros/?${params.toString()}`);
    content.replaceChildren();

    const form = element("form", "filter-bar");
    form.setAttribute("role", "search");
    const search = element("input", "filter-search");
    search.type = "search";
    search.name = "search";
    search.placeholder = "Buscar por título o autor";
    search.setAttribute("aria-label", "Buscar por título o autor");
    search.value = query.get("search") || "";

    const category = element("select", "filter-control");
    category.name = "categoria";
    category.setAttribute("aria-label", "Filtrar por categoría");
    for (const [value, label] of [
      ["", "Todas las categorías"],
      ["ingenieria", "Ingeniería"],
      ["literatura", "Literatura"],
    ]) {
      const option = element("option", "", label);
      option.value = value;
      category.append(option);
    }
    category.value = query.get("categoria") || "";

    const availability = element("select", "filter-control");
    availability.name = "disponible";
    availability.setAttribute("aria-label", "Filtrar por disponibilidad");
    for (const [value, label] of [
      ["", "Cualquier disponibilidad"],
      ["true", "Disponibles"],
      ["false", "Agotados"],
    ]) {
      const option = element("option", "", label);
      option.value = value;
      availability.append(option);
    }
    availability.value = query.get("disponible") || "";

    const from = element("input", "filter-year");
    from.type = "number";
    from.name = "anio__gte";
    from.min = "0";
    from.placeholder = "Desde";
    from.setAttribute("aria-label", "Año desde");
    from.value = query.get("anio__gte") || "";
    const to = element("input", "filter-year");
    to.type = "number";
    to.name = "anio__lte";
    to.min = "0";
    to.placeholder = "Hasta";
    to.setAttribute("aria-label", "Año hasta");
    to.value = query.get("anio__lte") || "";
    const submit = element("button", "button button-primary", "Buscar");
    submit.type = "submit";
    form.append(search, category, availability, from, to, submit);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      loadCatalog(new URLSearchParams(new FormData(form)).toString()).catch(
        renderError
      );
    });

    const summary = element(
      "p",
      "results-summary",
      `${data.count} libro(s) encontrados`
    );
    const grid = element("div", "book-grid");
    for (const book of data.results || []) {
      grid.append(bookCard(book, () => {
        loadCatalog(params.toString()).catch(renderError);
      }));
    }
    content.append(form, summary);
    if (!grid.childElementCount) {
      content.append(element("div", "empty-state", "No hay libros que coincidan con la búsqueda."));
    } else {
      content.append(grid);
    }

    if (data.previous || data.next) {
      const pagination = element("div", "pagination");
      if (data.previous) {
        const previous = element("button", "button button-outline", "← Anterior");
        previous.type = "button";
        previous.addEventListener("click", () => {
          const nextParams = new URL(data.previous, window.location.origin).searchParams;
          loadCatalog(nextParams.toString()).catch(renderError);
        });
        pagination.append(previous);
      }
      if (data.next) {
        const next = element("button", "button button-outline", "Siguiente →");
        next.type = "button";
        next.addEventListener("click", () => {
          const nextParams = new URL(data.next, window.location.origin).searchParams;
          loadCatalog(nextParams.toString()).catch(renderError);
        });
        pagination.append(next);
      }
      content.append(pagination);
    }
  }

  async function renderBookDetail() {
    const book = await api(`/api/libros/${app.dataset.bookId}/`);
    const layout = element("section", "detail-layout");
    const cover = element("div", "detail-cover", "B");
    cover.setAttribute("aria-hidden", "true");
    const details = element("div", "detail-card");
    details.append(
      element("span", "tag", book.categoria || "Libro"),
      element("h2", "detail-title", book.titulo),
      element(
        "p",
        "detail-author",
        book.autor && book.autor.nombre ? `Por ${book.autor.nombre}` : "Autor no registrado"
      ),
      element(
        "p",
        "availability",
        book.stock > 0 ? `${book.stock} ejemplar(es) disponibles` : "No hay ejemplares disponibles"
      )
    );
    const facts = element("dl", "book-facts");
    for (const [label, value] of [
      ["ISBN", book.isbn],
      ["Editorial", book.editorial],
      ["Año", book.anio],
      ["Estante", book.estante],
      ["Piso", book.piso],
    ]) {
      facts.append(element("dt", "", label), element("dd", "", String(value || "—")));
    }
    details.append(facts);
    const actions = element("div", "detail-actions");
    actions.append(favoriteButton(book));
    if (book.stock > 0) {
      const loanButton = element("button", "button button-primary", "Solicitar préstamo");
      loanButton.type = "button";
      loanButton.addEventListener("click", async () => {
        loanButton.disabled = true;
        try {
          const profile = await api("/api/usuarios/perfil/");
          const dueDate = new Date();
          dueDate.setDate(dueDate.getDate() + 7);
          const date = [
            dueDate.getFullYear(),
            String(dueDate.getMonth() + 1).padStart(2, "0"),
            String(dueDate.getDate()).padStart(2, "0"),
          ].join("-");
          await api("/api/prestamos/", {
            method: "POST",
            body: JSON.stringify({
              usuario: profile.id,
              libro: book.id,
              fecha_devolucion: date,
            }),
          });
          showMessage("Préstamo registrado. Puedes revisarlo en Mis préstamos.", "success");
        } catch (error) {
          showMessage(error.message, "error");
        } finally {
          loanButton.disabled = false;
        }
      });
      actions.append(loanButton);
    }
    details.append(actions);
    layout.append(cover, details);
    content.replaceChildren(layout);
  }

  async function renderLoans() {
    await renderLoansData(await api("/api/prestamos/"));
  }

  async function renderLoansData(data) {
    content.replaceChildren();
    const loans = data.results || [];
    if (!loans.length) {
      renderEmpty("Todavía no tienes préstamos registrados.");
      return;
    }
    const list = element("div", "loan-list");
    for (const loan of loans) {
      const card = element("article", "loan-card");
      const title = element("a", "book-title", loan.libro_titulo || `Préstamo #${loan.id}`);
      title.href = `/libros/${loan.libro}/`;
      const status = element("span", `status status-${loan.estado}`, loan.estado);
      const due = element("p", "muted", `Fecha de devolución: ${loan.fecha_devolucion}`);
      const remaining = element(
        "p",
        "loan-fine",
        loan.multa > 0 ? `Multa acumulada: S/ ${loan.multa}` : `Días restantes: ${loan.dias_restantes}`
      );
      card.append(title, status, due, remaining);
      if (loan.estado !== "devuelto") {
        const returnButton = element("button", "button button-outline", "Registrar devolución");
        returnButton.type = "button";
        returnButton.addEventListener("click", async () => {
          returnButton.disabled = true;
          try {
            await api(`/api/prestamos/${loan.id}/devolver/`, { method: "POST" });
            showMessage("Devolución registrada; el stock fue actualizado.", "success");
            await renderLoans();
          } catch (error) {
            showMessage(error.message, "error");
            returnButton.disabled = false;
          }
        });
        card.append(returnButton);
      }
      list.append(card);
    }
    content.append(list);
    if (data.next || data.previous) {
      const pagination = element("div", "pagination");
      for (const [label, url] of [
        ["← Anterior", data.previous],
        ["Siguiente →", data.next],
      ]) {
        if (!url) continue;
        const button = element("button", "button button-outline", label);
        button.type = "button";
        button.addEventListener("click", async () => {
          try {
            const parsedUrl = new URL(url, window.location.origin);
            await renderLoansData(
              await api(`${parsedUrl.pathname}${parsedUrl.search}`)
            );
          } catch (error) {
            showMessage(error.message, "error");
          }
        });
        pagination.append(button);
      }
      content.append(pagination);
    }
  }

  async function renderFavorites() {
    content.replaceChildren();
    const ids = readFavorites();
    if (!ids.length) {
      renderEmpty("Aún no agregaste libros a favoritos. Explora el catálogo para guardar uno.");
      return;
    }
    const results = await Promise.all(
      ids.map(async (id) => {
        try {
          return { book: await api(`/api/libros/${id}/`) };
        } catch (error) {
          return { id, error };
        }
      })
    );
    const grid = element("div", "book-grid");
    for (const result of results) {
      if (result.book) {
        grid.append(bookCard(result.book, renderFavorites));
      } else {
        const unavailable = element(
          "article",
          "book-card favorite-error",
          `El libro ${result.id} ya no está disponible (${result.error.message}).`
        );
        grid.append(unavailable);
      }
    }
    content.replaceChildren(grid);
  }

  async function renderProfile() {
    let profile;
    try {
      profile = await api("/api/usuarios/perfil/");
    } catch (error) {
      if (app.dataset.accountType === "Estudiante") throw error;
      const card = element("section", "profile-card");
      card.append(
        element("h2", "profile-title", app.dataset.displayName || username),
        element("p", "muted", app.dataset.accountType),
        element("p", "", app.dataset.email || "Correo no registrado")
      );
      content.replaceChildren(
        card,
        element(
          "div",
          "empty-state",
          "Esta cuenta de personal no tiene un perfil de estudiante ni historial de préstamos."
        )
      );
      return;
    }
    content.replaceChildren();
    const card = element("section", "profile-card");
    const name = element("h2", "profile-title", profile.nombre || username);
    const facts = element("dl", "profile-facts");
    const entries = [
      ["Tipo de usuario", profile.tipo],
      ["Carrera", profile.carrera],
      ["Correo", profile.email],
      ["Teléfono", profile.telefono || "No registrado"],
      ["Préstamos activos", profile.prestamos_activos],
    ];
    for (const [label, value] of entries) {
      facts.append(element("dt", "", label), element("dd", "", String(value ?? "—")));
    }
    card.append(name, facts);
    const historyTitle = element("h2", "section-title", "Historial de préstamos");
    const history = profile.historial_prestamos || [];
    if (!history.length) {
      content.append(card, historyTitle, element("div", "empty-state", "Todavía no tienes historial."));
      return;
    }
    const list = element("div", "loan-list");
    for (const loan of history) {
      const row = element("article", "loan-card");
      const title = element("strong", "", loan.libro);
      const dates = element(
        "p",
        "muted",
        `${loan.fecha_prestamo} → ${loan.fecha_devolucion}`
      );
      row.append(title, dates, element("span", `status status-${loan.estado}`, loan.estado));
      list.append(row);
    }
    content.append(card, historyTitle, list);
  }

  const renderers = {
    catalogo: () => loadCatalog(window.location.search.slice(1)),
    libro: renderBookDetail,
    prestamos: renderLoans,
    favoritos: renderFavorites,
    perfil: renderProfile,
  };

  Promise.resolve()
    .then(() => renderers[page]())
    .catch(renderError);
})();
