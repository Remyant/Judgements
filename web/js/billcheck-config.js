// Which bill-check backend the site uses. Leave BILLCHECK_BASE empty for the
// in-browser demo; set it to the website server's proxy for services/billcheck.
import { demoApi, httpApi } from './billcheck.js';
export * from './billcheck.js';
export const BILLCHECK_BASE = '';
export const api = BILLCHECK_BASE ? httpApi(BILLCHECK_BASE) : demoApi;
