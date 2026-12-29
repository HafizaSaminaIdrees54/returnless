# NimroseAttire

A responsive fashion storefront built with React and Vite. The current version is a frontend prototype: products, cart, wishlist, demo account, categories, and orders persist in the browser's local storage. Checkout uses mock Cash on Delivery and does not collect payment.

## Start locally

1. Install Node.js 20 or newer.
2. Install dependencies: `npm install`
3. Optional: copy `.env.example` to `.env` and set `VITE_API_BASE_URL` for a future API connection.
4. Start the development server: `npm run dev`

Vite prints the local URL (usually `http://localhost:5173`). Create a production bundle with `npm run build`, or preview it with `npm run preview`.

## Store features

- Home page, product grid, category and size/color/price filters, sorting, search, and product detail pages.
- Size selection, quantity controls, product gallery, review section, wishlist, and a modular ReturnLess demo flow on every product page.
- Persistent bag, quantity updates, item removal, shipping estimate, and mock COD checkout with required customer and address fields.
- Demo account creation/sign-in, order history, and confirmation page.
- Admin dashboard at `/#admin` for product/category changes, inventory, order review, and basic sales totals.

All demo data is stored per browser. Use the admin dashboard to add sample catalog entries or reset site data by clearing this site's local storage. Fashion photography is loaded from Unsplash, and typography uses Google Fonts, so those assets need an internet connection.

The ReturnLess custom element is served locally from `public/assets/returnless-widget.js`. Start the ReturnLess FastAPI backend and set `VITE_RETURNLESS_API_URL` in `.env` if it is not at `http://127.0.0.1:8000/api/v1`. Product pages accept a per-product `returnlessSku`; the current demo falls back to the ReturnLess sample SKU `OXF-001`.

## Backend integration

No backend is required to run the prototype. `src/config.js` exposes `API_BASE_URL` from `VITE_API_BASE_URL`; a production deployment should replace browser-only demo persistence and mock authentication/checkout with API calls. A FastAPI + SQLite/PostgreSQL service can be added independently without coupling it to the ReturnLess demo component.
