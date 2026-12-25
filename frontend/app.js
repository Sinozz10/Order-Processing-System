const API_BASE = "http://localhost:8000";
const TOKEN_KEY = "betweenPagesToken";
const PREVIEW_ADMIN = new URLSearchParams(window.location.search).get("preview") === "admin";

// Sample records for the ?preview=admin screen. They are never sent to the API.
const previewBooks = [
  { isbn: "9780123456789", title: "The Quiet Garden", price: 280, stock_qty: 12, threshold: 5 },
  { isbn: "9780987654321", title: "Maps for the Restless", price: 340, stock_qty: 2, threshold: 5 },
  { isbn: "9781234509876", title: "A Small History of Light", price: 415, stock_qty: 0, threshold: 3 },
];

const state = {
  token: localStorage.getItem(TOKEN_KEY),
  user: null,
  books: [],
  cartCount: 0,
  searchTimer: null,
  authMode: "login",
  // This will hold the inventory data for the admin panel
  inventory: [],
  inventorySearch: "",
  inventoryCategory: "",
  inventoryTimer: null,
  editingIsbn: null, 
};

const colors = ["#536d5d", "#bc7155", "#d0a15d", "#566a7e", "#8d6e70", "#61745d"];
const $ = (selector) => document.querySelector(selector);
const money = (value) => `${Number(value || 0).toFixed(2)} EGP`;
const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));

function formatValidationError(item) {
  const raw = String(item.msg || "");
  if (item.type === "value_error" || /^Value error,\s*/i.test(raw)) {
    return raw.replace(/^Value error,\s*/i, "");
  }
  const loc = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
  const label = loc ? String(loc).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase()) : "";
  const cleaned = raw
    .replace(/^String should /i, "must ")
    .replace(/^Input should /i, "must ");
  return label ? `${label} ${cleaned}.`.replace(/\.\.$/, ".") : cleaned;
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  if (state.token) headers.Authorization = `Bearer ${state.token}`;

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map(formatValidationError).join(" ")
      : data.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return data;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.remove("show"), 2800);
}

function setAccount(user) {
  state.user = user;
  const signedIn = Boolean(user);
  $("#account-label").textContent = signedIn ? `${user.first_name || user.username}` : "Guest";
  $("#account-button").textContent = signedIn ? "My account" : "Sign in"; // Better ya shabab
  $("#cart-nav").classList.toggle("hidden", !signedIn || user.role !== "customer");
  $("#orders-nav").classList.toggle("hidden", !signedIn || user.role !== "customer");
  $("#admin-nav").classList.toggle("hidden", !signedIn || user.role !== "admin");
}

function switchView(name) {
  document.querySelectorAll(".view").forEach((view) => view.classList.add("hidden"));
  $(`#${name}-view`).classList.remove("hidden");
  document.querySelectorAll(".nav-link").forEach((link) => {
    link.classList.toggle("active", link.dataset.view === name);
  });

  if (name === "catalog") loadBooks($("#search-input").value.trim());
  if (name === "cart") loadCart();
  if (name === "orders") loadMyOrders();
  if (name === "admin") {
    const activeTab = $(".admin-tab.active")?.dataset.adminPanel || "inventory";
    setAdminPanel(activeTab);
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderBooks(books) {
  const grid = $("#book-grid");
    if (!books.length) {
    grid.innerHTML = '<div class="empty-state">No books found. Try a title, author, ISBN, publisher or category.</div>';
    return;
  }

  // Admins manage stock from the Inventory tab, so they get no bag button here.
  const shopper = state.user?.role !== "admin";

  grid.innerHTML = books.map((book, index) => {
    const copies = Number(book.stock_qty);
    const available = copies > 0;
    const authors = Array.isArray(book.authors) && book.authors.length ? `by ${book.authors.join(", ")}` : "";
    const details = [book.category_name, book.publisher_name, book.publication_year].filter(Boolean).join(" · ");
    const button = shopper ? `
          <button class="button ${available ? "button-dark" : "button-light"}" data-add="${safe(book.isbn)}" ${available ? "" : "disabled"}>
            ${available ? "Add to bag" : "Unavailable"}
          </button>` : "";
    return `
      <article class="book-card">
        <div class="cover" style="--cover:${colors[index % colors.length]}">
          <div class="cover-inner">
            <p class="cover-title">${safe(book.title)}</p>
            <p class="cover-isbn">ISBN ${safe(book.isbn)}</p>
          </div>
        </div>
        <div class="book-info">
          <h3>${safe(book.title)}</h3>
          ${authors ? `<p class="book-byline">${safe(authors)}</p>` : ""}
          ${details ? `<p class="book-details">${safe(details)}</p>` : ""}
          <div class="book-meta">
            <span class="book-price">${money(book.price)}</span>
            <span class="stock-label ${available ? "" : "out"}">${available ? `${copies} in stock` : "Sold out"}</span>
          </div>${button}
        </div>
      </article>`;
  }).join("");
}

async function loadBooks(search = $("#search-input")?.value.trim() || "", category = $("#category-filter")?.value || "") {
  const message = $("#catalog-message");
  message.classList.add("hidden");
  $("#book-grid").innerHTML = '<div class="empty-state">Looking through the shelves…</div>';
  if (PREVIEW_ADMIN) {
    const query = search.toLowerCase();
    state.books = previewBooks.filter((book) => (!query || book.title.toLowerCase().includes(query) || book.isbn.includes(query)) && (!category || book.category_name === category));
    renderBooks(state.books);
    return;
  }
  try {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (category) params.set("category", category);
    const query = params.toString() ? `?${params}` : "";
    state.books = await api(`/books${query}`);
    renderBooks(state.books);
  } catch (error) {
    $("#book-grid").innerHTML = '<div class="empty-state">The bookshop could not load its shelves.</div>';
    message.textContent = `${error.message}. Check that the API is running at ${API_BASE}.`;
    message.classList.remove("hidden");
  }
}

async function loadCart() {
  const container = $("#cart-content");
  container.innerHTML = '<div class="empty-panel">Loading your bag…</div>';
  try {
    const cart = await api("/cart");
    state.cartCount = cart.items.reduce((sum, item) => sum + Number(item.quantity), 0);
    $("#cart-count").textContent = state.cartCount;
    if (!cart.items.length) {
      container.innerHTML = '<div class="empty-panel">Your bag is empty. There is always room for one more book.</div>';
      return;
    }

    const rows = cart.items.map((item) => `
      <div class="cart-row">
        <div><h3>${safe(item.title)}</h3><small>ISBN ${safe(item.isbn)} · ${money(item.unit_price)} each</small></div>
        <div class="qty-control">
          <button aria-label="Remove one ${safe(item.title)}" data-decrease="${safe(item.isbn)}">−</button>
          <span>${Number(item.quantity)}</span>
          <button aria-label="Add one ${safe(item.title)}" data-increase="${safe(item.isbn)}">+</button>
        </div>
        <strong>${money(item.item_subtotal)}</strong>
        <button class="icon-button" aria-label="Remove ${safe(item.title)}" data-remove="${safe(item.isbn)}">×</button>
      </div>`).join("");

    container.innerHTML = `
      <div class="cart-layout">
        <div class="cart-list">${rows}</div>
        <aside class="summary-card">
          <h3>Order summary</h3>
          <div class="summary-line"><span>Books</span><span>${state.cartCount} item${state.cartCount === 1 ? "" : "s"}</span></div>
          <div class="summary-line summary-total"><span>Total</span><span>${money(cart.total_price)}</span></div>
          <p class="muted">Delivery details are taken from your account.</p>
          <button class="button button-dark full-button" id="checkout-button">Continue to checkout</button>
        </aside>
      </div>`;
  } catch (error) {
    container.innerHTML = `<div class="empty-panel">${safe(error.message)}. Please sign in and try again.</div>`;
  }
}

async function loadMyOrders() {
  const container = $("#orders-content");
  container.innerHTML = '<div class="empty-panel">Loading your orders…</div>';
  try {
    const orders = await api("/reports/sales/my");
    if (!orders.length) {
      container.innerHTML = '<div class="empty-panel">No orders yet. Your next favourite is on the shelves.</div>';
      return;
    }
    container.innerHTML = orders.map((order) => {
      const totalCopies = order.items.reduce((sum, item) => sum + Number(item.quantity), 0);
      const itemRows = order.items.map((item) => `
        <tr>
          <td><strong>${safe(item.title)}</strong><br /><small class="muted">ISBN ${safe(item.isbn)}</small></td>
          <td>${Number(item.quantity)}</td>
          <td>${money(item.unit_price)}</td>
          <td><strong>${money(item.item_total)}</strong></td>
        </tr>`).join("");
      return `
      <article class="order-card">
        <div class="order-top">
          <div>
            <strong>Order #${safe(order.sale_id)}</strong>
            <p class="muted">${new Date(order.sale_date).toLocaleString()} · ${totalCopies} book${totalCopies === 1 ? "" : "s"}</p>
          </div>
          <div class="order-summary">
            <span class="status-pill">Complete</span>
            <p class="order-total">Total ${money(order.total_price)}</p>
          </div>
        </div>
        <div class="order-table-wrap">
          <table class="order-table">
            <thead><tr><th>Book</th><th>Qty</th><th>Unit price</th><th>Subtotal</th></tr></thead>
            <tbody>${itemRows}</tbody>
          </table>
        </div>
        <p class="muted order-foot">Paid with card ending in •••• ${safe(order.card_last4)}</p>
      </article>`;
    }).join("");
  } catch (error) {
    container.innerHTML = `<div class="empty-panel">${safe(error.message)}</div>`;
  }
}

const isLowStock = (book) => Number(book.stock_qty) < Number(book.threshold); 

//replinmshment orders
async function loadInventory() {
  const panel = $("#admin-inventory");
  panel.innerHTML = '<div class="empty-panel">Loading inventory…</div>';
  try {
    const books = PREVIEW_ADMIN ? previewBooks : await api("/books");
    const stockUnits = books.reduce((sum, book) => sum + Number(book.stock_qty), 0);
    const lowCount = books.filter(isLowStock).length;

    panel.innerHTML = `
      <div class="stats-grid">
        <div class="stat-card"><span>Book titles</span><strong>${books.length}</strong></div>
        <div class="stat-card"><span>Copies on hand</span><strong>${stockUnits}</strong></div>
        <div class="stat-card"><span>Need a restock</span><strong>${lowCount}</strong></div>
      </div>
      ${PREVIEW_ADMIN ? '<div class="notice">Admin preview · sample data only · changes are not saved</div>' : ""}
      <div class="panel-toolbar">
        <h2>Book inventory</h2>
        <div class="toolbar-actions">
          <select id="inventory-category" class="filter-select" aria-label="Filter inventory by category" ${PREVIEW_ADMIN ? "disabled" : ""}>
            <option value="">All categories</option>
            ${["Science", "Art", "Religion", "History", "Geography"].map((cat) => `<option value="${cat}" ${state.inventoryCategory === cat ? "selected" : ""}>${cat}</option>`).join("")}
          </select>
          <label class="search-box">
            <span aria-hidden="true">⌕</span>
            <input id="inventory-search" type="search" placeholder="Title, ISBN, author or publisher" aria-label="Search the inventory" value="${safe(state.inventorySearch)}" ${PREVIEW_ADMIN ? "disabled" : ""} />
          </label>
          <button class="button button-dark" id="new-book-button" ${PREVIEW_ADMIN ? "disabled" : ""}>Add a book</button>
        </div>
      </div>
      <div class="table-card"><table>
        <thead><tr><th>Book</th><th>Price</th><th>Copies</th><th>Threshold</th><th>Status</th><th>Stock and details</th></tr></thead>
        <tbody id="inventory-rows"></tbody>
      </table></div>`;

    if ((state.inventorySearch || state.inventoryCategory) && !PREVIEW_ADMIN) await searchInventory(state.inventorySearch, state.inventoryCategory);
    else renderInventoryRows(books);
  } catch (error) {
    panel.innerHTML = `<div class="empty-panel">${safe(error.message)}</div>`;
  }
}

function renderInventoryRows(books) {
  state.inventory = books;
  const body = $("#inventory-rows");
  if (!body) return;
  if (!books.length) {
    body.innerHTML = `<tr><td colspan="6">${state.inventorySearch || state.inventoryCategory ? "No books match that filter." : "No books have been added yet."}</td></tr>`;
    return;
  }
  const disabled = PREVIEW_ADMIN ? "disabled" : "";
  body.innerHTML = books.map((book) => {
    const low = isLowStock(book);
    return `
      <tr>
        <td><strong>${safe(book.title)}</strong><br /><small>${safe(book.isbn)}</small></td>
        <td>${money(book.price)}</td>
        <td>${Number(book.stock_qty)}</td>
        <td>${Number(book.threshold)}</td>
        <td><span class="status-pill ${low ? "low" : ""}">${low ? "Low stock" : "Healthy"}</span></td>
        <td class="row-actions">
          <button class="icon-button" data-stock-delta="-1" data-isbn="${safe(book.isbn)}" title="One copy out" aria-label="Remove one copy of ${safe(book.title)}" ${disabled}>−</button>
          <button class="icon-button" data-stock-delta="1" data-isbn="${safe(book.isbn)}" title="One copy in" aria-label="Add one copy of ${safe(book.title)}" ${disabled}>+</button>
          <button class="button button-small button-outline" data-edit-book="${safe(book.isbn)}" ${disabled}>Edit</button>
        </td>
      </tr>`;
  }).join("");
}

async function searchInventory(query = state.inventorySearch, category = state.inventoryCategory) {
  state.inventorySearch = query;
  state.inventoryCategory = category;
  try {
    const params = new URLSearchParams();
    if (query) params.set("search", query);
    if (category) params.set("category", category);
    const qs = params.toString() ? `?${params}` : "";
    const books = await api(`/books${qs}`);
    renderInventoryRows(books);
  } catch (error) {
    showToast(error.message);
  }
}

// The AFTER UPDATE trigger on book places a publisher order when stock goes
// from at or above the threshold to below it. When an edit makes that
// crossing, look the order up so the admin is told where to find it.
function crossedThreshold(before, after) {
  return Number(after.threshold) > 0
    && Number(before.stock_qty) >= Number(before.threshold)
    && Number(after.stock_qty) < Number(after.threshold);
}

async function stockChangeMessage(before, after, fallback) {
  if (!crossedThreshold(before, after)) return fallback;
  try {
    const orders = await api("/orders");
    const waiting = orders.some((order) => order.isbn === after.isbn && order.status === "Pending");
    if (waiting) return `${after.title} is now below its threshold. A replenishment order is waiting under Publisher orders.`;
  } catch (_) { /* the update itself succeeded, so fall back to the plain message */ }
  return fallback;
}

async function adjustStock(isbn, delta) {
  const before = state.inventory.find((book) => book.isbn === isbn);
  if (!before) return;
  try {
    const after = await api(`/books/${encodeURIComponent(isbn)}/stock`, {
      method: "PATCH",
      body: JSON.stringify({ delta }),
    });
    showToast(await stockChangeMessage(before, after, `${after.title}: ${after.stock_qty} cop${after.stock_qty === 1 ? "y" : "ies"} in stock.`));
    await loadInventory();
  } catch (error) {
    showToast(error.message);
  }
}

function authorOptionHTML(author, checked = false) {
  return `<label class="author-option"><input type="checkbox" name="author_ids" value="${Number(author.author_id)}" ${checked ? "checked" : ""} /><span>${safe(author.name)}</span></label>`;
}

function resetInlineCreators() {
  $("#new-publisher-box").hidden = true;
  $("#new-pub-name").value = "";
  $("#new-pub-address").value = "";
  $("#new-pub-phone").value = "";
  $("#new-pub-error").textContent = "";
  $("#new-author-box").hidden = true;
  $("#new-author-name").value = "";
  $("#new-author-error").textContent = "";
}

// The same dialog adds a new book or edits an existing one. Pass a book to edit it.
async function openBookForm(book = null) {
  const form = $("#book-form");
  const editing = Boolean(book);
  const categorySelect = form.elements.category_id;
  const publisherSelect = form.elements.publisher_id;
  const authorList = $("#author-checklist");
  state.editingIsbn = editing ? book.isbn : null;
  form.reset();
  resetInlineCreators();
  $("#book-error").textContent = "";

  $("#book-eyebrow").textContent = editing ? "Update the collection" : "Add to the collection";
  $("#book-heading").textContent = editing ? "Edit book" : "New book";
  $("#book-submit").textContent = editing ? "Save changes" : "Save book";
  $("#stock-label").textContent = editing ? "Copies in stock" : "Starting stock";
  form.elements.isbn.readOnly = editing;

  try {
    const [categories, publishers, authors, linkedAuthors] = await Promise.all([
      api("/books/categories"),
      api("/books/publishers"),
      api("/books/authors"),
      editing ? api(`/books/${encodeURIComponent(book.isbn)}/authors`) : Promise.resolve([]),
    ]);
    const linkedIds = new Set(linkedAuthors.map((author) => Number(author.author_id)));
    categorySelect.innerHTML = '<option value="">Choose category</option>' + categories.map((item) => `<option value="${Number(item.category_id)}">${safe(item.name)}</option>`).join("");
    publisherSelect.innerHTML = '<option value="">Choose publisher</option>' + publishers.map((item) => `<option value="${Number(item.publisher_id)}">${safe(item.name)}</option>`).join("");
    authorList.innerHTML = authors.length
      ? authors.map((item) => authorOptionHTML(item, linkedIds.has(Number(item.author_id)))).join("")
      : '<span class="muted">No authors yet. Add one above.</span>';

    if (editing) {
      form.elements.title.value = book.title;
      form.elements.isbn.value = book.isbn;
      form.elements.publication_year.value = book.publication_year;
      form.elements.price.value = Number(book.price).toFixed(2);
      form.elements.stock_qty.value = book.stock_qty;
      form.elements.threshold.value = book.threshold;
      categorySelect.value = String(book.category_id);
      publisherSelect.value = String(book.publisher_id);
    }
    $("#book-dialog").showModal();
  } catch (error) {
    showToast(`Could not load the book form: ${error.message}`);
  }
}

async function saveNewPublisher() {
  const name = $("#new-pub-name").value.trim();
  const address = $("#new-pub-address").value.trim();
  const phone = $("#new-pub-phone").value.trim();
  const errEl = $("#new-pub-error");
  errEl.textContent = "";
  if (!name || !address || !phone) {
    errEl.textContent = "Please enter publisher name, address, and phone.";
    return;
  }
  try {
    const created = await api("/books/publishers", {
      method: "POST",
      body: JSON.stringify({ name, address, phone }),
    });
    const publisherSelect = $("#book-form").elements.publisher_id;
    const option = document.createElement("option");
    option.value = String(created.publisher_id);
    option.textContent = created.name;
    publisherSelect.appendChild(option);
    publisherSelect.value = String(created.publisher_id);
    $("#new-publisher-box").hidden = true;
    $("#new-pub-name").value = "";
    $("#new-pub-address").value = "";
    $("#new-pub-phone").value = "";
    showToast(`Publisher "${created.name}" added.`);
  } catch (error) {
    errEl.textContent = error.message;
  }
}

async function saveNewAuthor() {
  const name = $("#new-author-name").value.trim();
  const errEl = $("#new-author-error");
  errEl.textContent = "";
  if (!name) {
    errEl.textContent = "Please enter an author name.";
    return;
  }
  try {
    const created = await api("/books/authors", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    const list = $("#author-checklist");
    if (list.querySelector(".muted")) list.innerHTML = "";
    list.insertAdjacentHTML("beforeend", authorOptionHTML(created, true));
    list.scrollTop = list.scrollHeight;
    $("#new-author-box").hidden = true;
    $("#new-author-name").value = "";
    showToast(`Author "${created.name}" added and selected.`);
  } catch (error) {
    errEl.textContent = error.message;
  }
}

async function loadPublisherOrders() {
  const panel = $("#admin-publisher-orders");
  panel.innerHTML = '<div class="empty-panel">Loading publisher orders…</div>';
  try {
    const orders = PREVIEW_ADMIN
      ? [
          { order_id: 14, isbn: "9780987654321", quantity: 18, order_date: "2026-12-12", status: "Pending" },
          { order_id: 13, isbn: "9781234509876", quantity: 10, order_date: "2026-12-08", status: "Confirmed" },
        ]
      : await api("/orders");
    const rows = orders.map((order) => `
      <tr>
        <td><strong>#${Number(order.order_id)}</strong></td>
        <td>${safe(order.isbn)}</td>
        <td>${Number(order.quantity)}</td>
        <td>${new Date(order.order_date).toLocaleDateString()}</td>
        <td><span class="status-pill ${order.status === "Pending" ? "pending" : ""}">${safe(order.status)}</span></td>
        <td>${order.status === "Pending" ? (PREVIEW_ADMIN ? '<span class="muted">Preview only</span>' : `<button class="button button-small button-dark" data-confirm-order="${Number(order.order_id)}">Confirm</button>`) : "—"}</td>
      </tr>`).join("");
    panel.innerHTML = `${PREVIEW_ADMIN ? '<div class="notice">Admin preview · sample data only · changes are not saved</div>' : ""}<div class="panel-toolbar"><h2>Publisher orders</h2></div><div class="table-card"><table><thead><tr><th>Order</th><th>ISBN</th><th>Quantity</th><th>Date</th><th>Status</th><th></th></tr></thead><tbody>${rows || '<tr><td colspan="6">No publisher orders yet.</td></tr>'}</tbody></table></div>`;
  } catch (error) {
    panel.innerHTML = `<div class="empty-panel">${safe(error.message)}</div>`;
  }
}

function renderReports() {
  const panel = $("#admin-reports");
  panel.innerHTML = `
    <div class="report-grid">
      <section class="report-card">
        <h3>Sales in a date range</h3>
        <form id="sales-report-form">
          <label>From<input name="start" type="date" required /></label>
          <label>To<input name="end" type="date" required /></label>
          <button class="button button-dark button-small" ${PREVIEW_ADMIN ? "disabled" : ""}>View report</button>
        </form><div class="report-result" id="sales-report-result"></div>
      </section>
      <section class="report-card">
        <h3>Top customers</h3><button class="button button-outline button-small" id="top-customers-button" ${PREVIEW_ADMIN ? "disabled" : ""}>Load report</button>
        <div class="report-result" id="top-customers-result">${PREVIEW_ADMIN ? "Reports will appear here when connected to the API." : ""}</div>
      </section>
      <section class="report-card">
        <h3>Best sellers by category</h3>
        <form id="category-report-form">
          <label>Category<select name="category_id" required><option value="">Choose category</option></select></label>
          <button class="button button-dark button-small" ${PREVIEW_ADMIN ? "disabled" : ""}>View report</button>
        </form><div class="report-result" id="category-report-result"></div>
      </section>
      <section class="report-card">
        <h3>Book replenishment orders</h3>
        <form id="book-orders-report-form">
          <label>Book<select name="isbn" required><option value="">Choose book</option></select></label>
          <button class="button button-dark button-small" ${PREVIEW_ADMIN ? "disabled" : ""}>View report</button>
        </form><div class="report-result" id="book-orders-report-result"></div>
      </section>
      <section class="report-card full-width">
        <h3>Pending publisher orders</h3>
        <button class="button button-outline button-small" id="pending-orders-report-button" ${PREVIEW_ADMIN ? "disabled" : ""}>Load report</button>
        <div class="report-result" id="pending-orders-report-result">${PREVIEW_ADMIN ? "Reports will appear here when connected to the API." : ""}</div>
      </section>
    </div>`;
  if (PREVIEW_ADMIN) {
    $("#category-report-form").elements.category_id.innerHTML = '<option value="">Connect the API to load categories</option>';
    $("#category-report-result").textContent = "Reports will appear here when connected to the API.";
    $("#book-orders-report-form").elements.isbn.innerHTML = '<option value="">Connect the API to load books</option>';
    $("#book-orders-report-result").textContent = "Reports will appear here when connected to the API.";
    return;
  }
  api("/books/categories").then((categories) => {
    $("#category-report-form").elements.category_id.innerHTML = '<option value="">Choose category</option>' + categories.map((item) => `<option value="${Number(item.category_id)}">${safe(item.name)}</option>`).join("");
  }).catch((error) => { $("#category-report-result").textContent = error.message; });
  api("/books").then((books) => {
    $("#book-orders-report-form").elements.isbn.innerHTML = '<option value="">Choose book</option>' + books.map((item) => `<option value="${safe(item.isbn)}">${safe(item.title)} (${safe(item.isbn)})</option>`).join("");
  }).catch((error) => { $("#book-orders-report-result").textContent = error.message; });
}

function setAdminPanel(name) {
  document.querySelectorAll(".admin-panel").forEach((panel) => panel.classList.add("hidden"));
  $(`#admin-${name}`).classList.remove("hidden");
  document.querySelectorAll(".admin-tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.adminPanel === name));
  if (name === "inventory") loadInventory();
  if (name === "publisher-orders") loadPublisherOrders();
  if (name === "reports") renderReports();
}

async function updateCart(isbn, action) {
  try {
    if (action === "increase") await api(`/cart/${encodeURIComponent(isbn)}?quantity=1`, { method: "POST" });
    if (action === "decrease") await api(`/cart/decrease/${encodeURIComponent(isbn)}`, { method: "DELETE" });
    if (action === "remove") await api(`/cart/${encodeURIComponent(isbn)}`, { method: "DELETE" });
    await loadCart();
  } catch (error) {
    showToast(error.message);
  }
}

async function signOut() {
  try { await api("/auth/logout", { method: "POST" }); } catch (_) { /* the token can still be cleared locally */ }
  state.token = null;
  localStorage.removeItem(TOKEN_KEY);
  setAccount(null);
  state.cartCount = 0;
  $("#cart-count").textContent = "0";
  switchView("catalog");
  showToast("You have signed out.");
}

// Opens "My account" with the details as they are in the database right now, so the form never shows something stale from an earlier sign-in.
async function openProfile() {
  const form = $("#profile-form");
  form.reset();
  $("#profile-error").textContent = "";
  try {
    const user = await api("/auth/me");
    state.user = user;
    $("#profile-username").textContent = `Signed in as ${user.username}`;
    for (const field of ["first_name", "last_name", "email", "phone", "shipping_address"]) {
      form.elements[field].value = user[field] ?? "";
    }
    // The schema requires a phone and an address for customers only.
    const customer = user.role === "customer";
    form.elements.phone.required = customer;
    form.elements.shipping_address.required = customer;
    $("#profile-dialog").showModal();
  } catch (error) {
    showToast(error.message);
  }
}

function setAuthMode(mode) {
  state.authMode = mode;
  const signup = mode === "signup";
  $("#auth-eyebrow").textContent = signup ? "A new chapter" : "Welcome back";
  $("#auth-title").textContent = signup ? "Create account" : "Sign in";
  $("#auth-submit").textContent = signup ? "Create account" : "Sign in";
  $("#auth-toggle").textContent = signup ? "Already have an account? Sign in" : "New here? Create an account";
  $("#signup-fields").hidden = !signup;
  for (const field of $("#signup-fields").querySelectorAll("input")) field.required = signup;
  $("#auth-form").elements.password.autocomplete = signup ? "new-password" : "current-password";
  $("#auth-error").textContent = "";
}

document.addEventListener("click", async (event) => {
  const viewButton = event.target.closest("[data-view]");
  if (viewButton) return switchView(viewButton.dataset.view);

  const addButton = event.target.closest("[data-add]");
  if (addButton) {
    if (!state.user) {
      setAuthMode("login");
      $("#auth-dialog").showModal();
      return;
    }
    try {
      await api(`/cart/${encodeURIComponent(addButton.dataset.add)}?quantity=1`, { method: "POST" });
      state.cartCount += 1;
      $("#cart-count").textContent = state.cartCount;
      showToast("Added to your bag.");
    } catch (error) { showToast(error.message); }
  }

  const closeButton = event.target.closest("[data-close]");
  if (closeButton) $(`#${closeButton.dataset.close}`).close();

  const decrease = event.target.closest("[data-decrease]");
  if (decrease) updateCart(decrease.dataset.decrease, "decrease");
  const increase = event.target.closest("[data-increase]");
  if (increase) updateCart(increase.dataset.increase, "increase");
  const remove = event.target.closest("[data-remove]");
  if (remove) updateCart(remove.dataset.remove, "remove");

  const adminTab = event.target.closest("[data-admin-panel]");
  if (adminTab) setAdminPanel(adminTab.dataset.adminPanel);

  if (event.target.id === "new-book-button") openBookForm();
  
  const editBook = event.target.closest("[data-edit-book]");
  if (editBook) {
    const book = state.inventory.find((item) => item.isbn === editBook.dataset.editBook);
    if (book) openBookForm(book);
  }

  const stockButton = event.target.closest("[data-stock-delta]");
  if (stockButton) adjustStock(stockButton.dataset.isbn, Number(stockButton.dataset.stockDelta));
  if (event.target.id === "toggle-new-publisher") {
    const box = $("#new-publisher-box");
    box.hidden = !box.hidden;
    $("#new-pub-error").textContent = "";
    if (!box.hidden) $("#new-pub-name").focus();
  }
  if (event.target.id === "cancel-new-publisher") {
    $("#new-publisher-box").hidden = true;
    $("#new-pub-error").textContent = "";
  }
  if (event.target.id === "save-new-publisher") saveNewPublisher();

  if (event.target.id === "toggle-new-author") {
    const box = $("#new-author-box");
    box.hidden = !box.hidden;
    $("#new-author-error").textContent = "";
    if (!box.hidden) $("#new-author-name").focus();
  }
  if (event.target.id === "cancel-new-author") {
    $("#new-author-box").hidden = true;
    $("#new-author-error").textContent = "";
  }
  if (event.target.id === "save-new-author") saveNewAuthor();

  const confirmOrder = event.target.closest("[data-confirm-order]");
  if (confirmOrder) {
    try { await api(`/orders/confirm/${confirmOrder.dataset.confirmOrder}`, { method: "POST" }); loadPublisherOrders(); loadBooks($("#search-input").value.trim()); showToast("Publisher order confirmed; stock was updated."); }
    catch (error) { showToast(error.message); }
  }

  if (event.target.id === "account-button") {
  if (state.user) openProfile();
  else { setAuthMode("login"); $("#auth-dialog").showModal(); }
  }
  if (event.target.id === "profile-signout") {
    $("#profile-dialog").close();
    signOut();
  }
  if (event.target.id === "auth-toggle") setAuthMode(state.authMode === "login" ? "signup" : "login");
  if (event.target.id === "checkout-button") { $("#checkout-error").textContent = ""; $("#checkout-dialog").showModal(); }
  if (event.target.id === "top-customers-button") {
    try {
      const customers = await api("/reports/sales/top_customers");
      $("#top-customers-result").innerHTML = customers.length
        ? customers.map((customer, index) => `<div>${index + 1}. ${safe(customer.first_name)} ${safe(customer.last_name)} — ${money(customer.total_spent)}</div>`).join("")
        : "No sales in the last three months.";
    } catch (error) { $("#top-customers-result").textContent = error.message; }
  }
  if (event.target.id === "pending-orders-report-button") {
    try {
      const orders = await api("/reports/orders/unconfirmed");
      $("#pending-orders-report-result").innerHTML = orders.length
        ? `<div class="table-card"><table><thead><tr><th>Order ID</th><th>ISBN</th><th>Quantity</th><th>Order Date</th></tr></thead><tbody>${orders.map((order) => `
            <tr>
              <td><strong>#${Number(order.order_id)}</strong></td>
              <td>${safe(order.isbn)}</td>
              <td>${Number(order.quantity)}</td>
              <td>${new Date(order.order_date).toLocaleDateString()}</td>
            </tr>`).join("")}</tbody></table></div>`
        : "No pending publisher orders.";
    } catch (error) { $("#pending-orders-report-result").textContent = error.message; }
  }
});

$("#search-input").addEventListener("input", (event) => {
  window.clearTimeout(state.searchTimer);
  state.searchTimer = window.setTimeout(() => loadBooks(event.target.value.trim()), 250);
});
$("#category-filter").addEventListener("change", () => loadBooks());

// The inventory panel is redrawn on every load, so listen on the panel itself rather than on the search box, and redraw only the table rows while typing.
$("#admin-inventory").addEventListener("input", (event) => {
  if (event.target.id !== "inventory-search") return;
  window.clearTimeout(state.inventoryTimer);
  state.inventoryTimer = window.setTimeout(() => searchInventory(event.target.value.trim(), state.inventoryCategory), 250);
});
$("#admin-inventory").addEventListener("change", (event) => {
  if (event.target.id !== "inventory-category") return;
  searchInventory(state.inventorySearch, event.target.value);
});

$("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  const body = state.authMode === "signup"
    ? {
        username: values.username.trim(),
        password: values.password,
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
        email: values.email.trim(),
        phone: values.phone.trim(),
        shipping_address: values.shipping_address.trim(),
      }
    : { username: values.username.trim(), password: values.password };
  $("#auth-error").textContent = "";
  if (state.authMode === "signup") {
    const missing = ["first_name", "last_name", "email", "phone", "shipping_address", "username"].find((k) => !body[k]);
    if (missing) {
      $("#auth-error").textContent = `${missing.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())} cannot be blank.`;
      return;
    }
  } else if (!body.username) {
    $("#auth-error").textContent = "Username cannot be blank.";
    return;
  }
  try {
    const result = await api(`/auth/${state.authMode === "signup" ? "signup" : "login"}`, { method: "POST", body: JSON.stringify(body) });
    state.token = result.access_token;
    localStorage.setItem(TOKEN_KEY, state.token);
    const user = await api("/auth/me");
    setAccount(user);
    $("#auth-dialog").close();
    form.reset();
    showToast(`Welcome${user.first_name ? `, ${user.first_name}` : ""}!`);
    if (user.role === "admin") switchView("admin");
    else { await refreshCartCount(); }
  } catch (error) { $("#auth-error").textContent = error.message; }
});

$("#book-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  const authorIds = Array.from(form.querySelectorAll('input[name="author_ids"]:checked')).map((el) => Number(el.value));
  const stockQty = Number(values.stock_qty);
  const threshold = Number(values.threshold);
  const editingIsbn = state.editingIsbn;

  $("#book-error").textContent = "";
  if (!authorIds.length) {
    $("#book-error").textContent = "Please select at least one author.";
    return;
  }
  // Only a new book is held to this. When editing, letting stock drop below the threshold is allowed on purpose: that is what places a publisher order.
  if (!editingIsbn && stockQty < threshold) {
    $("#book-error").textContent = "Starting stock cannot be less than the low stock threshold.";
    return;
  }
    // The API expects numbers for these fields, not strings.
    const payload = {
    title: values.title.trim(),
    publisher_id: Number(values.publisher_id),
    category_id: Number(values.category_id),
    publication_year: Number(values.publication_year),
    price: Number(values.price),
    stock_qty: stockQty,
    threshold,
    author_ids: authorIds,
  };
  try {
    let message;
    if (editingIsbn) {
      const before = state.inventory.find((book) => book.isbn === editingIsbn);
      const after = await api(`/books/${encodeURIComponent(editingIsbn)}`, { method: "PUT", body: JSON.stringify(payload) });
      message = before ? await stockChangeMessage(before, after, "Book details saved.") : "Book details saved.";
    } else {
      await api("/books", { method: "POST", body: JSON.stringify({ isbn: values.isbn.trim(), ...payload }) });
      message = "Book added to the collection.";
    }
    $("#book-dialog").close();
    form.reset();
    resetInlineCreators();
    state.editingIsbn = null;
    showToast(message);
    loadInventory();
    loadBooks($("#search-input").value.trim());
  } catch (error) { $("#book-error").textContent = error.message; }
});

// The profile form is used to update the user's details and/or password. The API updates only the fields it is given, so send only what actually changed.
$("#profile-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  const error = $("#profile-error");
  error.textContent = "";

  // the API updates just the fields it is given. -- bug catched hena.
  const requiredFields = state.user.role === "customer"
    ? ["first_name", "last_name", "email", "phone", "shipping_address"]
    : ["first_name", "last_name", "email"];
  const changes = {};
  for (const field of ["first_name", "last_name", "email", "phone", "shipping_address"]) {
    const value = values[field].trim();
    if (!value && requiredFields.includes(field)) {
      error.textContent = `${field.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())} cannot be blank.`;
      return;
    }
    if (value && value !== (state.user[field] ?? "")) changes[field] = value;
  }
  if (values.password || values.password_confirm) {
    if (values.password !== values.password_confirm) {
      error.textContent = "The two passwords do not match.";
      return;
    }
    changes.password = values.password;
  }
  if (!Object.keys(changes).length) {
    $("#profile-dialog").close();
    showToast("Nothing to change.");
    return;
  }

  try {
    const updated = await api("/auth/me", { method: "POST", body: JSON.stringify(changes) });
    setAccount(updated);
    $("#profile-dialog").close();
    form.reset();
    showToast(changes.password ? "Your details and password are saved." : "Your details are saved.");
  } catch (err) { error.textContent = err.message; }
});

// Closing a dialog with × or Escape should not leave half-typed details behind, least of all a password or a card number.
$("#auth-dialog").addEventListener("close", () => {
  $("#auth-form").reset();
  $("#auth-error").textContent = "";
});
$("#checkout-dialog").addEventListener("close", () => {
  $("#checkout-form").reset();
  $("#checkout-error").textContent = "";
});

const expiryInput = $("#checkout-form").elements.expiry_date;
expiryInput.addEventListener("invalid", () => {
  if (expiryInput.validity.patternMismatch) expiryInput.setCustomValidity("Enter the expiry date as MM/YY, for example 08/29.");
});
expiryInput.addEventListener("input", () => expiryInput.setCustomValidity(""));


$("#checkout-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  values.card_number = values.card_number.replace(/[\s-]/g, "");
  $("#checkout-error").textContent = "";
  try {
    await api("/checkout", { method: "POST", body: JSON.stringify(values) });
    $("#checkout-dialog").close();
    form.reset();
    state.cartCount = 0;
    $("#cart-count").textContent = "0";
    showToast("Order placed. Thanks for visiting!");
    switchView("orders");
    await refreshCartCount();
  } catch (error) { $("#checkout-error").textContent = error.message; }
});

$("#admin-reports").addEventListener("change", (event) => {
  if (event.target.name === "start" && event.target.form?.id === "sales-report-form") {
    event.target.form.elements.end.min = event.target.value;
  }
});

$("#admin-reports").addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(event.target));
  try {
    if (event.target.id === "sales-report-form") {
      if (values.end < values.start) {
        $("#sales-report-result").innerHTML = '<p class="form-error">The "To" date must be on or after the "From" date.</p>';
        return;
      }
      const params = new URLSearchParams({ start: values.start, end: values.end });
      const report = await api(`/reports/sales?${params}`);
      $("#sales-report-result").innerHTML = `Sales total: <strong>${money(report.total_sales)}</strong><br />Copies sold: <strong>${Number(report.total_quantity)}</strong>`;
    }
    if (event.target.id === "category-report-form") {
      const books = await api(`/reports/category/top_books/${values.category_id}`);
      $("#category-report-result").innerHTML = books.length
        ? books.map((book, index) => `<div>${index + 1}. ${safe(book.title)} — ${Number(book.total_sales)} sold</div>`).join("")
        : "No sales recorded in this category yet.";
    }
    if (event.target.id === "book-orders-report-form") {
      const report = await api(`/reports/orders/book/${encodeURIComponent(values.isbn)}`);
      const count = Number(report.total_orders || 0);
      const selectedLabel = event.target.elements.isbn.selectedOptions[0]?.textContent || values.isbn;
      $("#book-orders-report-result").innerHTML = `${safe(selectedLabel)}<br />Ordered from publisher: <strong>${count} time${count === 1 ? "" : "s"}</strong>`;
    }
  } catch (error) {
    const resultMap = {
      "sales-report-form": "#sales-report-result",
      "category-report-form": "#category-report-result",
      "book-orders-report-form": "#book-orders-report-result",
    };
    const result = $(resultMap[event.target.id] || "#sales-report-result");
    result.innerHTML = `<p class="form-error">${safe(error.message)}</p>`;
  }
});

async function refreshCartCount() {
  if (!state.user || state.user.role !== "customer") return;
  try {
    const cart = await api("/cart");
    state.cartCount = cart.items.reduce((sum, item) => sum + Number(item.quantity), 0);
    $("#cart-count").textContent = state.cartCount;
  } catch (_) { /* the header can still be used if the cart is temporarily unavailable */ }
}

async function start() {
  await loadBooks();
  if (PREVIEW_ADMIN) {
    setAccount({ first_name: "Admin", username: "admin", role: "admin" });
    switchView("admin");
    return;
  }
  if (state.token) {
    try {
      setAccount(await api("/auth/me"));
      await refreshCartCount();
    } catch (_) {
      state.token = null;
      localStorage.removeItem(TOKEN_KEY);
      setAccount(null);
    }
  }
  if (state.user?.role === "admin") switchView("admin");
}

start();
