(() => {
  const api = '/api';
  const tokenKey = 'tecnomarket_token';
  const cartKey = 'tecnomarket_cart';
  const grid = document.querySelector('#product-grid');
  const searchForm = document.querySelector('#search-form');
  const searchInput = document.querySelector('#search-input');
  const categoryTabs = document.querySelector('.category-tabs');
  const sortSelect = document.querySelector('#sort-select');
  const catalogMessage = document.querySelector('#catalog-message');
  const loadMore = document.querySelector('#load-more');
  const overlay = document.querySelector('#overlay');
  const drawer = document.querySelector('#cart-drawer');
  const cartItems = document.querySelector('#cart-items');
  const emptyCart = document.querySelector('#empty-cart');
  const drawerFooter = document.querySelector('#drawer-footer');
  const checkoutForm = document.querySelector('#checkout-form');
  const loginModal = document.querySelector('#login-modal');
  const loginForm = document.querySelector('#login-form');
  const loginError = document.querySelector('#login-error');
  const toast = document.querySelector('#toast');

  let token = localStorage.getItem(tokenKey);
  let cart = readLocalCart();
  let category = '';
  let page = 1;
  let hasNextPage = false;
  let toastTimer;

  function readLocalCart() {
    try {
      return JSON.parse(localStorage.getItem(cartKey) || '[]');
    } catch (error) {
      console.error('No se pudo leer el carrito guardado.', error);
      return [];
    }
  }

  function saveLocalCart() {
    localStorage.setItem(cartKey, JSON.stringify(cart));
    updateCartCount();
  }

  async function request(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
    if (token) headers.set('Authorization', `Token ${token}`);
    const response = await fetch(`${api}${path}`, { ...options, headers });
    const data = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
      if (response.status === 401 && token) {
        token = null;
        localStorage.removeItem(tokenKey);
        document.querySelector('#account-label').textContent = 'Ingresar';
      }
      const message = data?.detail || Object.values(data || {}).flat().join(' ') || 'No se pudo completar la solicitud.';
      throw new Error(message);
    }
    return data;
  }

  function money(value) {
    return new Intl.NumberFormat('es-PE', { style: 'currency', currency: 'PEN' }).format(Number(value || 0));
  }

  function productEmoji(product) {
    const text = `${product.categoria?.nombre || ''} ${product.nombre || ''}`.toLowerCase();
    if (text.includes('laptop') || text.includes('notebook')) return '▰';
    if (text.includes('smartphone') || text.includes('phone')) return '▯';
    if (text.includes('ssd') || text.includes('componente')) return '◈';
    if (text.includes('teclado')) return '⌨';
    if (text.includes('mouse')) return '◉';
    return '⌁';
  }

  function showToast(message) {
    toast.textContent = message;
    toast.classList.add('show');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove('show'), 2800);
  }

  function renderProducts(products, append = false) {
    if (!append) grid.replaceChildren();
    if (!products.length && !append) {
      const empty = document.createElement('p');
      empty.className = 'empty-products';
      empty.textContent = 'No encontramos productos con esos filtros. Prueba otra búsqueda.';
      grid.append(empty);
      return;
    }
    products.forEach((product) => {
      const card = document.createElement('article');
      card.className = 'product-card';

      const art = document.createElement('div');
      art.className = 'product-art';
      const emoji = document.createElement('span');
      emoji.className = 'product-emoji';
      emoji.textContent = productEmoji(product);
      art.append(emoji);
      if (Number(product.descuento) > 0) {
        const badge = document.createElement('span');
        badge.className = 'discount-badge';
        badge.textContent = `-${product.descuento}%`;
        art.append(badge);
      }

      const content = document.createElement('div');
      content.className = 'product-content';
      const brand = document.createElement('div');
      brand.className = 'product-brand';
      brand.textContent = product.marca || 'TecnoMarket';
      const name = document.createElement('h3');
      name.className = 'product-name';
      name.textContent = product.nombre;
      const rating = document.createElement('div');
      rating.className = 'rating-line';
      const stars = document.createElement('span');
      stars.className = 'rating-stars';
      stars.textContent = '★★★★★';
      const ratingValue = document.createElement('span');
      ratingValue.textContent = Number(product.rating_promedio || 0).toFixed(1);
      rating.append(stars, ratingValue);
      const priceLine = document.createElement('div');
      priceLine.className = 'price-line';
      const price = document.createElement('span');
      price.className = 'current-price';
      price.textContent = money(product.precio_con_descuento || product.precio);
      priceLine.append(price);
      if (Number(product.descuento) > 0) {
        const oldPrice = document.createElement('span');
        oldPrice.className = 'old-price';
        oldPrice.textContent = money(product.precio);
        priceLine.append(oldPrice);
      }
      const addButton = document.createElement('button');
      addButton.className = 'add-button';
      addButton.type = 'button';
      addButton.disabled = !product.disponible;
      addButton.textContent = product.disponible ? '+ Agregar al carrito' : 'Agotado';
      if (product.disponible) addButton.addEventListener('click', () => addToCart(product));
      content.append(brand, name, rating, priceLine, addButton);
      card.append(art, content);
      grid.append(card);
    });
  }

  async function loadProducts(append = false) {
    catalogMessage.textContent = 'Cargando productos…';
    if (!append) page = 1;
    const params = new URLSearchParams({ page: String(page), ordering: sortSelect.value });
    if (category) params.set('categoria', category);
    if (searchInput.value.trim()) params.set('search', searchInput.value.trim());
    try {
      const data = await request(`/productos/?${params.toString()}`);
      renderProducts(data.results || [], append);
      hasNextPage = Boolean(data.next);
      loadMore.hidden = !hasNextPage;
      catalogMessage.textContent = `${data.count} productos para descubrir`;
    } catch (error) {
      catalogMessage.textContent = 'No se pudo cargar el catálogo.';
      if (!append) {
        grid.replaceChildren();
        const message = document.createElement('p');
        message.className = 'empty-products';
        message.textContent = error.message;
        grid.append(message);
      }
    }
  }

  function productForCart(productId) {
    return cart.find((item) => Number(item.product.id) === Number(productId));
  }

  function normalizeServerCart(data) {
    return (data.items || []).map((item) => ({
      id: item.id,
      product: item.producto,
      quantity: item.cantidad,
    }));
  }

  async function refreshServerCart() {
    const data = await request('/carrito/');
    cart = normalizeServerCart(data);
    updateCartCount();
    renderCart();
  }

  async function addToCart(product) {
    if (token) {
      try {
        const data = await request('/carrito/agregar/', {
          method: 'POST',
          body: JSON.stringify({ producto_id: product.id, cantidad: 1 }),
        });
        cart = normalizeServerCart(data);
        updateCartCount();
        renderCart();
        showToast('Producto agregado al carrito');
      } catch (error) {
        showToast(error.message);
      }
      return;
    }
    const existing = productForCart(product.id);
    if (existing) existing.quantity += 1;
    else cart.push({ product, quantity: 1 });
    saveLocalCart();
    renderCart();
    showToast('Producto agregado al carrito');
  }

  function updateCartCount() {
    const count = cart.reduce((total, item) => total + Number(item.quantity), 0);
    document.querySelector('#cart-count').textContent = count;
    document.querySelector('#drawer-count').textContent = `(${count})`;
  }

  function renderCart() {
    cartItems.replaceChildren();
    emptyCart.hidden = cart.length > 0;
    drawerFooter.hidden = cart.length === 0;
    checkoutForm.hidden = cart.length === 0;
    let subtotal = 0;
    cart.forEach((item) => {
      const product = item.product;
      const unitPrice = Number(product.precio_con_descuento || product.precio);
      subtotal += unitPrice * item.quantity;
      const row = document.createElement('div');
      row.className = 'cart-row';
      const thumb = document.createElement('div');
      thumb.className = 'cart-thumb';
      thumb.textContent = productEmoji(product);
      const info = document.createElement('div');
      const name = document.createElement('div');
      name.className = 'cart-product-name';
      name.textContent = product.nombre;
      const price = document.createElement('div');
      price.className = 'cart-product-price';
      price.textContent = money(unitPrice);
      const quantity = document.createElement('div');
      quantity.className = 'quantity-control';
      const minus = document.createElement('button');
      minus.type = 'button';
      minus.textContent = '−';
      minus.setAttribute('aria-label', 'Reducir cantidad');
      minus.addEventListener('click', () => changeQuantity(item, -1));
      const count = document.createElement('span');
      count.textContent = item.quantity;
      const plus = document.createElement('button');
      plus.type = 'button';
      plus.textContent = '+';
      plus.setAttribute('aria-label', 'Aumentar cantidad');
      plus.addEventListener('click', () => changeQuantity(item, 1));
      quantity.append(minus, count, plus);
      info.append(name, price, quantity);
      const line = document.createElement('div');
      line.className = 'cart-line-total';
      line.textContent = money(unitPrice * item.quantity);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'remove-item';
      remove.textContent = 'Quitar';
      remove.addEventListener('click', () => removeFromCart(item));
      line.append(remove);
      row.append(thumb, info, line);
      cartItems.append(row);
    });
    const tax = subtotal * 0.18;
    document.querySelector('#cart-subtotal').textContent = money(subtotal);
    document.querySelector('#cart-tax').textContent = money(tax);
    document.querySelector('#cart-total').textContent = money(subtotal + tax);
    updateCartCount();
  }

  async function changeQuantity(item, difference) {
    const quantity = item.quantity + difference;
    try {
      if (token) {
        if (quantity < 1) {
          await request('/carrito/eliminar/', {
            method: 'POST',
            body: JSON.stringify({ producto_id: item.product.id }),
          });
        } else {
          await request('/carrito/actualizar/', {
            method: 'POST',
            body: JSON.stringify({ item_id: item.id, cantidad: quantity }),
          });
        }
        await refreshServerCart();
      } else {
        if (quantity < 1) cart = cart.filter((line) => line !== item);
        else item.quantity = quantity;
        saveLocalCart();
        renderCart();
      }
    } catch (error) {
      showToast(error.message);
    }
  }

  async function removeFromCart(item) {
    try {
      if (token) {
        await request('/carrito/eliminar/', {
          method: 'POST',
          body: JSON.stringify({ producto_id: item.product.id }),
        });
        await refreshServerCart();
      } else {
        cart = cart.filter((line) => line !== item);
        saveLocalCart();
        renderCart();
      }
    } catch (error) {
      showToast(error.message);
    }
  }

  function showOverlay() {
    overlay.classList.add('visible');
  }

  function hideOverlayIfClosed() {
    if (!drawer.classList.contains('open') && !loginModal.classList.contains('open')) {
      overlay.classList.remove('visible');
    }
  }

  function openCart() {
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
    showOverlay();
    if (token) refreshServerCart().catch((error) => showToast(error.message));
  }

  function closeCart() {
    if (!drawer.classList.contains('open')) return;
    document.querySelector('#cart-open').focus({ preventScroll: true });
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
    hideOverlayIfClosed();
  }

  function openLogin() {
    loginModal.classList.add('open');
    loginModal.setAttribute('aria-hidden', 'false');
    showOverlay();
  }

  function closeLogin() {
    if (!loginModal.classList.contains('open')) return;
    document.querySelector('#login-open').focus({ preventScroll: true });
    loginModal.classList.remove('open');
    loginModal.setAttribute('aria-hidden', 'true');
    hideOverlayIfClosed();
  }

  async function migrateGuestCart() {
    const guestCart = readLocalCart();
    if (guestCart.length) {
      for (const item of guestCart) {
        await request('/carrito/agregar/', {
          method: 'POST',
          body: JSON.stringify({ producto_id: item.product.id, cantidad: item.quantity }),
        });
      }
      localStorage.removeItem(cartKey);
    }
    await refreshServerCart();
  }

  async function submitLogin(event) {
    event.preventDefault();
    loginError.textContent = '';
    const formData = new FormData(loginForm);
    try {
      const response = await fetch(`${api}/token/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: formData.get('username'),
          password: formData.get('password'),
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Usuario o contraseña incorrectos.');
      token = data.token;
      localStorage.setItem(tokenKey, token);
      document.querySelector('#account-label').textContent = String(formData.get('username'));
      await migrateGuestCart();
      closeLogin();
      showToast('Sesión iniciada correctamente');
    } catch (error) {
      loginError.textContent = error.message;
    }
  }

  async function submitCheckout() {
    if (!token) {
      openLogin();
      showToast('Inicia sesión para continuar con tu compra');
      return;
    }
    if (!checkoutForm.reportValidity()) return;
    const formData = new FormData(checkoutForm);
    try {
      const order = await request('/carrito/checkout/', {
        method: 'POST',
        body: JSON.stringify({
          direccion_envio: formData.get('direccion_envio'),
          metodo_pago: formData.get('metodo_pago'),
        }),
      });
      cart = [];
      saveLocalCart();
      renderCart();
      closeCart();
      checkoutForm.reset();
      showToast(`¡Compra confirmada! Orden #${order.id}`);
      loadProducts();
    } catch (error) {
      showToast(error.message);
    }
  }

  searchForm.addEventListener('submit', (event) => {
    event.preventDefault();
    loadProducts();
    document.querySelector('#catalogo').scrollIntoView({ behavior: 'smooth' });
  });
  categoryTabs.addEventListener('click', (event) => {
    const button = event.target.closest('[data-category]');
    if (!button) return;
    category = button.dataset.category;
    categoryTabs.querySelectorAll('.category-tab').forEach((tab) => tab.classList.toggle('active', tab === button));
    loadProducts();
  });
  sortSelect.addEventListener('change', () => loadProducts());
  loadMore.addEventListener('click', () => {
    if (!hasNextPage) return;
    page += 1;
    loadProducts(true);
  });
  document.querySelector('#cart-open').addEventListener('click', openCart);
  document.querySelector('#cart-close').addEventListener('click', closeCart);
  document.querySelector('#continue-shopping').addEventListener('click', closeCart);
  document.querySelector('#login-open').addEventListener('click', () => {
    if (token) {
      token = null;
      localStorage.removeItem(tokenKey);
      cart = readLocalCart();
      document.querySelector('#account-label').textContent = 'Ingresar';
      renderCart();
      showToast('Sesión cerrada');
      return;
    }
    openLogin();
  });
  document.querySelector('#login-close').addEventListener('click', closeLogin);
  document.querySelector('#checkout-button').addEventListener('click', submitCheckout);
  loginForm.addEventListener('submit', submitLogin);
  overlay.addEventListener('click', () => {
    closeCart();
    closeLogin();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeCart();
      closeLogin();
    }
  });

  updateCartCount();
  renderCart();
  loadProducts();
  if (token) {
    document.querySelector('#account-label').textContent = 'Mi cuenta';
    refreshServerCart().catch((error) => showToast(error.message));
  }
})();
