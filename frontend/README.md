# Between Pages frontend

A small vanilla HTML, CSS, and JavaScript frontend for the bookstore API. It has a book catalog, customer sign-in and sign-up, a shopping bag, checkout, order history, and a simple admin area for inventory, publisher orders, and reports.

## Run it

1. Start the FastAPI backend on `http://localhost:8000`.
2. From the repository root, serve this folder on port 5173:

   ```sh
   python -m http.server 5173 --directory frontend
   ```

3. Open `http://localhost:5173` in a browser.

To preview the admin layout without starting the API, open `http://localhost:5173/?preview=admin`. That page uses sample data and disables actions that would change the database.

The API address is set near the top of `app.js` in `API_BASE`. The API needs to allow `http://localhost:5173` in its CORS settings. The backend's sample CORS settings already include this origin.

The checkout screen is for the class project API only. It does not take a real payment; the backend keeps only the last four card digits.
