// ============================================================
//  BLS Bot Panel — Backend adresi yapılandırması
// ============================================================
//  - Lokal geliştirmede (localhost/127.0.0.1) otomatik olarak
//    http://localhost:8000 adresine bağlanır.
//  - Canlıda (Vercel) aşağıdaki PROD_API kullanılır.
//
//  DEPLOY SONRASI: Railway backend adresini alınca PROD_API'yi
//  güncelle (sonunda "/" OLMAYACAK). Örn:
//    const PROD_API = "https://blsbot-backend.up.railway.app";
// ============================================================
(function () {
  const PROD_API = "https://DEGISTIR-railway-backend-adresin.up.railway.app";

  const host = window.location.hostname;
  const isLocal = host === "localhost" || host === "127.0.0.1" || host === "";

  // Konsolda uyarı: PROD_API hâlâ placeholder ise
  if (!isLocal && PROD_API.includes("DEGISTIR")) {
    console.error(
      "[BLS Panel] config.js içindeki PROD_API henüz güncellenmemiş! " +
      "Railway backend adresini yazman gerekiyor."
    );
  }

  window.BLS_API = isLocal ? "http://localhost:8000" : PROD_API;
})();
