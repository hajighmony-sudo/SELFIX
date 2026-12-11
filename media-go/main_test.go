package main

import (
	"net/http/httptest"
	"testing"
)

func TestAuthorization(t *testing.T) {
	s := server{token: "test-secret"}
	request := httptest.NewRequest("POST", "/v1/video-note", nil)
	if s.authorized(request) {
		t.Fatal("request without bearer token must be rejected")
	}
	request.Header.Set("Authorization", "Bearer wrong-secret")
	if s.authorized(request) {
		t.Fatal("wrong bearer token must be rejected")
	}
	request.Header.Set("Authorization", "Bearer test-secret")
	if !s.authorized(request) {
		t.Fatal("valid bearer token must be accepted")
	}
}

func TestHealthMethodIsRestricted(t *testing.T) {
	s := server{token: "test-secret"}
	request := httptest.NewRequest("POST", "/health", nil)
	response := httptest.NewRecorder()
	s.health(response, request)
	if response.Code != 405 {
		t.Fatalf("expected 405, got %d", response.Code)
	}
}
