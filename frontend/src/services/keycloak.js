import Keycloak from 'keycloak-js';

const keycloak = new Keycloak({
  url: import.meta.env.VITE_KEYCLOAK_URL || 'http://localhost:8181',
  realm: import.meta.env.VITE_KEYCLOAK_REALM || 'fitness-oauth2',
  clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID || 'fitness-frontend',
});

let initPromise = null;

/** Initialise once (React StrictMode runs effects twice; Keycloak may only be initialised once). */
export function initKeycloak() {
  if (!initPromise) {
    initPromise = keycloak.init({
      onLoad: 'login-required',
      pkceMethod: 'S256',
      checkLoginIframe: false,
    });
  }
  return initPromise;
}

export default keycloak;
