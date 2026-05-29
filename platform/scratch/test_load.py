import sys
import traceback

try:
    print("Step 1: Adding paths...")
    sys.path.insert(0, 'd:/daima/VoxCPM2/VoxCPM/src')
    
    print("Step 2: Importing VoxCPM...")
    from voxcpm.core import VoxCPM
    
    print("Step 3: Initializing model with enable_denoiser=True...")
    model = VoxCPM(
        'd:/daima/VoxCPM2/platform/data/models/openbmb__VoxCPM2',
        device='cuda',
        optimize=True,
        enable_denoiser=True
    )
    print("Step 4: Load success!")
except BaseException as e:
    print(f"!!! BASE EXCEPTION OCCURRED: {type(e).__name__} ({e}) !!!")
    traceback.print_exc()
    sys.exit(1)
