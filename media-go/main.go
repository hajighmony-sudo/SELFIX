package main

import (
	"context"
	"crypto/subtle"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const maxVideoBytes int64 = 100 * 1024 * 1024

type server struct {
	token string
}

func (s server) authorized(r *http.Request) bool {
	provided := strings.TrimSpace(strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer "))
	return provided != "" && len(provided) == len(s.token) &&
		subtle.ConstantTimeCompare([]byte(provided), []byte(s.token)) == 1
}

func (s server) health(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	_, _ = io.WriteString(w, `{"ok":true,"service":"selfix-media-go"}`)
}

func (s server) videoNote(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	if !s.authorized(r) {
		http.Error(w, "unauthorized", http.StatusUnauthorized)
		return
	}
	r.Body = http.MaxBytesReader(w, r.Body, maxVideoBytes+(2<<20))
	if err := r.ParseMultipartForm(8 << 20); err != nil {
		http.Error(w, "invalid or oversized multipart upload", http.StatusBadRequest)
		return
	}
	if r.MultipartForm != nil {
		defer r.MultipartForm.RemoveAll()
	}
	file, header, err := r.FormFile("file")
	if err != nil {
		http.Error(w, "missing file field", http.StatusBadRequest)
		return
	}
	defer file.Close()
	if header.Size <= 0 || header.Size > maxVideoBytes {
		http.Error(w, "video must be between 1 byte and 100 MiB", http.StatusRequestEntityTooLarge)
		return
	}

	workDir, err := os.MkdirTemp("", "selfix-go-media-*")
	if err != nil {
		http.Error(w, "temporary storage unavailable", http.StatusInternalServerError)
		return
	}
	defer os.RemoveAll(workDir)

	inputPath := filepath.Join(workDir, "input.bin")
	outputPath := filepath.Join(workDir, "video-note.mp4")
	input, err := os.OpenFile(inputPath, os.O_CREATE|os.O_WRONLY|os.O_EXCL, 0600)
	if err != nil {
		http.Error(w, "could not create temporary input", http.StatusInternalServerError)
		return
	}
	written, copyErr := io.Copy(input, io.LimitReader(file, maxVideoBytes+1))
	closeErr := input.Close()
	if copyErr != nil || closeErr != nil || written <= 0 || written > maxVideoBytes {
		http.Error(w, "invalid or oversized video", http.StatusRequestEntityTooLarge)
		return
	}

	ctx, cancel := context.WithTimeout(r.Context(), 100*time.Second)
	defer cancel()
	probe := exec.CommandContext(ctx, "ffprobe", "-v", "error", "-show_entries", "format=duration",
		"-of", "default=noprint_wrappers=1:nokey=1", inputPath)
	probeOutput, err := probe.Output()
	if err != nil {
		http.Error(w, "could not inspect video; verify ffprobe is installed", http.StatusUnprocessableEntity)
		return
	}
	duration, err := strconv.ParseFloat(strings.TrimSpace(string(probeOutput)), 64)
	if err != nil || duration <= 0 || duration > 60 {
		http.Error(w, "video-note duration must be at most 60 seconds", http.StatusUnprocessableEntity)
		return
	}

	ffmpeg := exec.CommandContext(ctx, "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
		"-i", inputPath, "-map", "0:v:0", "-map", "0:a?",
		"-vf", "scale=640:640:force_original_aspect_ratio=increase,crop=640:640,fps=30,setsar=1",
		"-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
		"-c:a", "aac", "-b:a", "96k", "-t", "60", "-movflags", "+faststart", outputPath)
	if output, err := ffmpeg.CombinedOutput(); err != nil {
		log.Printf("ffmpeg failed: %v", err)
		_ = output
		http.Error(w, "video conversion failed", http.StatusUnprocessableEntity)
		return
	}
	info, err := os.Stat(outputPath)
	if err != nil || info.Size() <= 0 || info.Size() > maxVideoBytes {
		http.Error(w, "converted video is empty or exceeds 100 MiB", http.StatusRequestEntityTooLarge)
		return
	}

	w.Header().Set("Content-Type", "video/mp4")
	w.Header().Set("Content-Length", fmt.Sprintf("%d", info.Size()))
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Content-Disposition", `attachment; filename="selfix-video-note.mp4"`)
	http.ServeFile(w, r, outputPath)
}

func main() {
	token := strings.TrimSpace(os.Getenv("MEDIA_WORKER_TOKEN"))
	if token == "" {
		log.Fatal("MEDIA_WORKER_TOKEN must be configured")
	}
	s := server{token: token}
	mux := http.NewServeMux()
	mux.HandleFunc("/health", s.health)
	mux.HandleFunc("/v1/video-note", s.videoNote)
	httpServer := &http.Server{
		Addr:              ":8080",
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       120 * time.Second,
		WriteTimeout:      120 * time.Second,
		IdleTimeout:       60 * time.Second,
	}
	log.Printf("SELFIX Go media worker listening on %s", httpServer.Addr)
	log.Fatal(httpServer.ListenAndServe())
}
