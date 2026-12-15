"""CPU quantizations; the downloading helper verifies SHA-256 before use."""
from offline_model_benchmark import MODELS, get_model
CHECKSUMS={
    "4":"00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4",
    "9":"03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8"
}
def fetch(name):
    for size,sha in CHECKSUMS.items():
        key="qwen35-"+size+"b"
        if name==key:
            model="Qwen3.5-"+size+"B"
            MODELS[key]=("unsloth/"+model+"-GGUF",[(model+"-Q4_K_M.gguf",sha)])
            break
    return get_model(name)
