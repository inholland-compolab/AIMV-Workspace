$gpu = nvidia-smi 2>$null
$model = "/models/" # /models/Qwen3-8B-Q6_K.gguf
$host_port = 9100
if ($LASTEXITCODE -eq 0) {
    $image = "ghcr.io/ggml-org/llama.cpp:server-cuda"
	Write-Host "NVIDIA GPU detected" -ForegroundColor Yellow
}
else {
    $image = "ghcr.io/ggml-org/llama.cpp:server"
    Write-Host "Using CPU image" -ForegroundColor Yellow
}

docker run -d -it `
  --name llama-server `
  --network ai-network `
  --gpus all `
  -p ${host_port}:8080 `
  -v "${PWD}\models:/models" `
  $image `
  --host 0.0.0.0 `
  --port 8080 `
  --n-gpu-layers 999 `
  --model $model `
  
  Write-Host "llama-server is running. At host port $host_port"