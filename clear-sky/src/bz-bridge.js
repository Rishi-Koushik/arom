/* Loads the shared WebCrypto module (a copy of Project1/webcrypto/bzcrypto.js) for the classic scripts. */
import * as C from "./bzcrypto.js";
window.BZC = C;
window.dispatchEvent(new Event("bzc-ready"));
