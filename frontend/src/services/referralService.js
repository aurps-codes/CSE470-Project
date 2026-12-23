import { apiRequest } from "./api";

export function getOverview() {
  return apiRequest("/referrals/me");
}

export function checkCode(code) {
  return apiRequest("/referrals/codes/" + encodeURIComponent(code));
}

export function simulateFirstPayment() {
  return apiRequest("/referrals/demo/first-payment", "POST");
}
