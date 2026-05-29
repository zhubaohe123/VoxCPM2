import os
import sys

def download_modelscope(model_dir):
    try:
        from modelscope import snapshot_download
        print(f"Attempting to download model from ModelScope (OpenBMB/VoxCPM2) to: {model_dir}...")
        snapshot_download('OpenBMB/VoxCPM2', local_dir=model_dir)
        print('Model downloaded successfully from ModelScope')
        return True
    except Exception as e:
        print(f'ModelScope download failed: {e}')
        return False

def download_huggingface(model_dir):
    try:
        from huggingface_hub import snapshot_download
        print(f"Attempting to download model from Hugging Face (openbmb/VoxCPM2) to: {model_dir}...")
        os.environ.setdefault('HF_ENDPOINT', 'https://hf-mirror.com')
        snapshot_download('openbmb/VoxCPM2', local_dir=model_dir)
        print('Model downloaded successfully from Hugging Face')
        return True
    except Exception as e:
        print(f'Hugging Face download failed: {e}')
        return False

def main():
    if len(sys.argv) < 2:
        print("Usage: download_model.py <model_dir>")
        sys.exit(1)
        
    model_dir = sys.argv[1]
    
    # Try ModelScope first
    if download_modelscope(model_dir):
        sys.exit(0)
        
    # Try Hugging Face fallback
    if download_huggingface(model_dir):
        sys.exit(0)
        
    print("\n[ERROR] Both ModelScope and Hugging Face downloads failed.")
    print('Please download manually and place the files under:')
    print(f'  {model_dir}')
    print('Links:')
    print('  https://modelscope.cn/models/OpenBMB/VoxCPM2')
    print('  https://huggingface.co/openbmb/VoxCPM2')
    sys.exit(1)

if __name__ == "__main__":
    main()
