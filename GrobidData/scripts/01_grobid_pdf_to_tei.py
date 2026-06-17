import os
import requests
from pathlib import Path
from tqdm import tqdm
import time
import shutil

PDF_DIR = Path("scripts/fail_3")
TEI_DIR = Path("data/tei")
FAIL_DIR = Path("scripts/fail")
GROBID_URL = "http://localhost:8070/api/processFulltextDocument"
HEALTH_CHECK_URL = "http://localhost:8070/api/isalive"

TEI_DIR.mkdir(parents=True, exist_ok=True)
FAIL_DIR.mkdir(parents=True, exist_ok=True)
BATCH_SIZE = 20
BATCH_DELAY = 30

def check_grobid_health():
    try:
        r = requests.get(HEALTH_CHECK_URL, timeout=10)
        return r.status_code == 200
    except:
        return False

def wait_for_grobid(max_wait=120):
    print("等待 Grobid 服务恢复...")
    start = time.time()
    while time.time() - start < max_wait:
        if check_grobid_health():
            print("Grobid 服务已恢复")
            return True
        time.sleep(5)
    print("Grobid 服务未恢复，请手动检查")
    return False

def pdf_to_tei(pdf_path: Path, out_path: Path):
    with open(pdf_path, "rb") as f:
        files = {"input": (pdf_path.name, f, "application/pdf")}
        data = {
            "consolidateHeader": "1",
            "consolidateCitations": "1",
            "includeRawCitations": "1",
            "includeRawAffiliations": "1",
            "teiCoordinates": "ref,biblStruct,figure,formula,s",
            "segmentSentences": "1"
        }
        
        r = requests.post(GROBID_URL, files=files, data=data, timeout=600)
        
    if r.status_code != 200:
        raise RuntimeError(f"GROBID failed: {r.status_code} {r.text[:500]}")
    
    out_path.write_text(r.text, encoding="utf-8")

def main():
    pdf_files = sorted(PDF_DIR.glob("*.pdf"))
    
    if not pdf_files:
        print("No PDF files found")
        return
    
    pending_files = []
    for pdf_path in pdf_files:
        out_path = TEI_DIR / f"{pdf_path.stem}.tei.xml"
        if not (out_path.exists() and out_path.stat().st_size > 1000):
            pending_files.append(pdf_path)
    
    print(f"Total: {len(pdf_files)}, Pending: {len(pending_files)}")
    print(f"Batch size: {BATCH_SIZE}, Batch delay: {BATCH_DELAY}s")
    print(f"Fail directory: {FAIL_DIR}")
    
    total_success = 0
    total_failed = 0
    failed_files = []
    
    for batch_idx in range(0, len(pending_files), BATCH_SIZE):
        batch = pending_files[batch_idx:batch_idx + BATCH_SIZE]
        batch_num = batch_idx // BATCH_SIZE + 1
        total_batches = (len(pending_files) + BATCH_SIZE - 1) // BATCH_SIZE
        
        print(f"\n{'='*60}")
        print(f"批次 {batch_num}/{total_batches} ({len(batch)} 个文件)")
        print(f"{'='*60}")
        
        if not check_grobid_health():
            if not wait_for_grobid():
                print("终止处理")
                break
        
        batch_success = 0
        batch_failed = 0
        
        for pdf_path in tqdm(batch, desc=f"Batch {batch_num}"):
            out_path = TEI_DIR / f"{pdf_path.stem}.tei.xml"
            
            max_retries = 2
            success = False
            
            for attempt in range(max_retries):
                try:
                    pdf_to_tei(pdf_path, out_path)
                    batch_success += 1
                    success = True
                    break
                except Exception as e:
                    if "503" in str(e):
                        print(f"\nGrobid 服务过载，等待 {BATCH_DELAY} 秒...")
                        time.sleep(BATCH_DELAY)
                        if not check_grobid_health():
                            wait_for_grobid()
                    
                    if attempt < max_retries - 1:
                        time.sleep(10)
                    else:
                        error_msg = str(e)[:100]
                        print(f"\n[FAIL] {pdf_path.name}: {error_msg}")
                        
                        fail_dest = FAIL_DIR / pdf_path.name
                        try:
                            shutil.copy2(pdf_path, fail_dest)
                            print(f"  -> 已复制到: {fail_dest}")
                        except Exception as copy_err:
                            print(f"  -> 复制失败: {copy_err}")
        
            if not success:
                batch_failed += 1
                failed_files.append(pdf_path.name)
        
        total_success += batch_success
        total_failed += batch_failed
        
        print(f"批次完成：成功 {batch_success}, 失败 {batch_failed}")
        
        if batch_idx + BATCH_SIZE < len(pending_files):
            print(f"休息 {BATCH_DELAY} 秒再继续下一批...")
            time.sleep(BATCH_DELAY)
    
    print(f"\n{'='*60}")
    print(f"全部完成！成功: {total_success}, 失败: {total_failed}")
    print(f"失败文件已保存到: {FAIL_DIR}")
    print(f"{'='*60}")

    if failed_files:
        fail_list_file = FAIL_DIR / "failed_files_list.txt"
        with open(fail_list_file, "w", encoding="utf-8") as f:
            f.write(f"失败文件列表 (共 {len(failed_files)} 个)\n")
            f.write(f"生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("="*60 + "\n\n")
            for filename in failed_files:
                f.write(f"{filename}\n")
        print(f"\n失败文件列表已保存到: {fail_list_file}")

if __name__ == "__main__":
    main()