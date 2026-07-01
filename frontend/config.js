// Backend (Railway) adresi.
// Lokalde (localhost/127.0.0.1) otomatik http://localhost:8000'e bağlanır.
// Canlıda (Vercel) aşağıdaki PROD_API adresini kullanır — DEPLOY SONRASI güncelle.
(function () {
  const PROD_API = "https://DEGISTIR-railway-backend-adresin.up.railway.app";
  const host = window.location.hostname;
  const isLocal = host === "localhost" || host === "127.0.0.1" || host === "";
  window.BLS_API = isLocal ? "http://localhost:8000" : PROD_API;
})();
