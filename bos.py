#!/usr/bin/env python3
import os, sys, struct, subprocess, shutil, time

DIR = os.path.dirname(os.path.abspath(__file__))

BOOT_ASM = """\
.intel_syntax noprefix
.code16
.globl _start
_start:
    mov byte ptr [boot_drive], dl
    xor ax,ax; mov ds,ax; mov es,ax; mov ss,ax; mov sp,0x7C00
    mov dx,0x3FB; mov al,0x80; out dx,al
    mov dx,0x3F8; mov al,0x01; out dx,al
    mov dx,0x3F9; xor al,al; out dx,al
    mov dx,0x3FB; mov al,0x03; out dx,al
    mov dx,0x3FA; mov al,0xC7; out dx,al
    mov dx,0x3FC; mov al,0x0B; out dx,al
    mov si,offset msg; call print16
    mov dl,[boot_drive]; mov si,offset dap; mov ah,0x42; int 0x13; jc err
    jmp 0x0600:0x0000
err:
    mov si,offset err_msg; call print16
    mov ah,0x00; int 0x16; int 0x19
print16:
    lodsb; or al,al; jz end1
    mov ah,0x0E; mov bx,0x0007; int 0x10
    push ax; mov dx,0x3F8; out dx,al; pop ax; jmp print16
end1: ret
msg:     .asciz "BOS v1.0\\r\\n"
err_msg: .asciz "Boot err\\r\\n"
.align 2
dap:
    .byte 0x10,0x00
dap_sectors:.word 0
    .word 0x0000,0x0600
    .quad 1
.org 500
kernel_lba:  .word 0
stage2_sectors:.word 0
kernel_sectors:.word 0
boot_drive:.byte 0
.org 510
    .word 0xAA55
"""

TARGET_BOOT_ASM = """\
.intel_syntax noprefix
.code16
.globl _start
_start:
    mov byte ptr [boot_drive], dl
    xor ax,ax; mov ds,ax; mov es,ax; mov ss,ax; mov sp,0x7C00
    mov dx,0x3FB; mov al,0x80; out dx,al
    mov dx,0x3F8; mov al,0x01; out dx,al
    mov dx,0x3F9; xor al,al; out dx,al
    mov dx,0x3FB; mov al,0x03; out dx,al
    mov dx,0x3FA; mov al,0xC7; out dx,al
    mov dx,0x3FC; mov al,0x0B; out dx,al
    mov si,offset msg; call print16
    call enable_a20
    mov ax,0x0013; int 0x10
    mov dl,[boot_drive]; mov si,offset dap; mov ah,0x42; int 0x13; jc err
    mov si,offset ok_msg; call print16
    cli; lgdt [gdt_desc]; mov eax,cr0; or al,1; mov cr0,eax; jmp 0x08:offset pmode32
enable_a20:
    push ax
1:  in al,0x64; test al,0x02; jnz 1b; mov al,0xD1; out 0x64,al
2:  in al,0x64; test al,0x02; jnz 2b; mov al,0xDF; out 0x60,al
3:  in al,0x64; test al,0x02; jnz 3b; mov al,0xFF; out 0x64,al
4:  in al,0x64; test al,0x02; jnz 4b; pop ax; ret
err:
    mov si,offset err_msg; call print16
    mov ah,0x00; int 0x16; int 0x19
print16:
    lodsb; or al,al; jz end1
    mov ah,0x0E; mov bx,0x0007; int 0x10
    push ax; mov dx,0x3F8; out dx,al; pop ax; jmp print16
end1: ret
msg: .asciz "BOS\\r\\n"
ok_msg: .asciz "Kernel loaded\\r\\n"
err_msg: .asciz "Disk err\\r\\n"
boot_drive: .byte 0
.align 2
dap:
    .byte 0x10,0x00
dap_sectors:.word 106
    .word 0x0000,0x07E0
    .quad 1
.align 16
gdt:   .quad 0
    .word 0xFFFF,0,0x9A00,0x00CF
    .word 0xFFFF,0,0x9200,0x00CF
gdt_desc:.word gdt_desc-gdt-1; .long gdt
.code32
pmode32:
    mov ax,0x10; .byte 0x8E,0xD8; .byte 0x8E,0xD0; .byte 0x8E,0xC0
    mov esp,0x90000; call 0x7E00; hlt
.org 510
    .word 0xAA55
"""

STAGE2_ASM = """\
.intel_syntax noprefix
.code16
.globl _start
_start:
    xor ax,ax; mov ds,ax; mov es,ax; mov ss,ax; mov sp,0x7C00
    mov bx,cs; cmp bh,0x06; je .reloc_done
    mov si,0x7C00; mov di,0x6000; mov cx,(.end - _start + 1) >> 1; cld; rep movsw
    ljmp 0:(.reloc_done - _start + 0x6000)
.reloc_done:
    cmp dl,0xE0; jae .cdboot
    mov si,offset target_boot_blob; mov di,0x5000; mov cx,256; cld; rep movsw
    mov si,offset msg_s2; call print16
    mov ax,ds:[0x7DF4]; mov [kofs],ax
    mov ax,ds:[0x7DF6]; mov [ssz],ax
    mov ax,ds:[0x7DF8]; mov [ksz],ax
    mov si,offset msg_menu; call print16
    jmp menu_loop
.cdboot:
    mov [cd_dl],dl
    mov si,offset msg_s2; call print16
    mov si,offset msg_cd; call print16
    mov dl,[cd_dl]
    mov dword ptr [kdap_lba],35; mov dword ptr [kdap_lba+4],0
    mov word ptr [kdap_sectors],1
    mov word ptr [kdap+4],0; mov word ptr [kdap+6],0x07E0
    mov cx,27
    mov dl,[cd_dl]
.cd_loop:
    mov ah,0x42; int 0x13; jc kerr
    add word ptr [kdap+6],0x80
    inc dword ptr [kdap_lba]
    loop .cd_loop
    jmp kernel_cont
menu_loop:
boot_kernel:
    mov si,offset msg_load; call print16
    mov dl,ds:[0x7DFA]
    mov si,offset kdap
    mov ax,[ksz]; mov [kdap_sectors],ax
    mov ax,[kofs]; mov [kdap_lba],ax; mov word ptr [kdap_lba+2],0
    mov ah,0x42; int 0x13; jc kerr
kernel_cont:
    call enable_a20
    mov ax,0x0013; int 0x10
    cli; lgdt [gdt_desc]; mov eax,cr0; or al,1; mov cr0,eax; jmp 0x08:offset pmode32
kerr:
    mov si,offset errk; call print16
    mov ah,0x00; int 0x16; int 0x19
do_install:
    mov byte ptr [ntgt],0; xor cx,cx; xor bx,bx
.probe:
    mov dl,cl; add dl,0x80
    cmp dl,ds:[0x7DFA]; je .next
    push dx
    mov ah,0x15; int 0x13
    pop dx
    cmp ah,2; jb .next
    mov [tlist+bx],dl; inc bx
    mov al,bl; add al,'0'; call putc
    mov al,'.'; call putc; mov al,' '; call putc
    mov al,dl; push ax; shr al,4; call hex_nibble; pop ax; and al,0x0F; call hex_nibble
    cmp ah,3; jne .fixd
    mov si,offset rem; call print16; jmp .next
.fixd:  mov si,offset fix; call print16
.next:  inc cl; cmp cl,8; jb .probe
    cmp bl,0; jne .hvt
    mov si,offset ntgt_msg; call print16; jmp menu_loop
.hvt:
    mov [ntgt],bl
    mov si,offset pick; call print16
    xor ax,ax; int 0x16; cmp al,27; je menu_loop
    sub al,'1'; jc .hvt; cmp al,[ntgt]; jae .hvt
    movzx bx,al; mov dl,[tlist+bx]; mov [target_dl],dl
    mov si,offset ask; call print16
    mov al,[target_dl]; push ax; shr al,4; call hex_nibble; pop ax; mov al,[target_dl]; and al,0x0F; call hex_nibble
    mov si,offset qm; call print16
    xor ax,ax; int 0x16
    cmp al,'y'; je .wr; cmp al,'Y'; je .wr; jmp menu_loop
.wr:
    mov si,offset wr; call print16
    mov si,offset kdap
    mov word ptr [si+4],0x0000; mov word ptr [si+6],0x0500
    mov dword ptr [si+8],0; mov dword ptr [si+12],0
    mov word ptr [si+2],1
    mov dl,[target_dl]; mov ah,0x43; xor al,al; int 0x13; jc .we
    mov word ptr [si+4],0x0000; mov word ptr [si+6],0x07E0
    mov ax,1; mov dword ptr [si+8],eax; mov dword ptr [si+12],0
    mov ax,[ksz]; mov word ptr [si+2],ax
    mov dl,[target_dl]; mov ah,0x43; xor al,al; int 0x13; jc .we
    mov si,offset dmsg; call print16
    xor ax,ax; int 0x16; int 0x19
.we:
    mov si,offset wemsg; call print16
    xchg al,ah; push ax; shr al,4; call hex_nibble; pop ax; and al,0x0F; call hex_nibble
    jmp menu_loop
enable_a20:
    push ax
1:  in al,0x64; test al,0x02; jnz 1b; mov al,0xD1; out 0x64,al
2:  in al,0x64; test al,0x02; jnz 2b; mov al,0xDF; out 0x60,al
3:  in al,0x64; test al,0x02; jnz 3b; mov al,0xFF; out 0x64,al
4:  in al,0x64; test al,0x02; jnz 4b; pop ax; ret
pmode32:
    mov ax,0x10; .byte 0x8E,0xD8; .byte 0x8E,0xD0; .byte 0x8E,0xC0
    mov esp,0x90000; call 0x7E00; hlt
putc:
    push ax; mov ah,0x0E; mov bx,0x0007; int 0x10
    mov dx,0x3F8; out dx,al; pop ax; ret
hex_nibble:
    add al,'0'; cmp al,'9'; jle 1f; add al,7
1:  call putc; ret
print16:
    lodsb; or al,al; jz end1
    mov ah,0x0E; mov bx,0x0007; int 0x10
    push ax; mov dx,0x3F8; out dx,al; pop ax; jmp print16
end1: ret
msg_s2:.asciz "Stage2 loaded\\r\\n"
msg_menu:.asciz "[B]oot [I]nstall\\r\\n"
msg_load:.asciz "Loading kernel\\r\\n"
errk:  .asciz "Kernel err\\r\\n"
rem:   .asciz " r\\r\\n"
fix:   .asciz " f\\r\\n"
ntgt_msg:.asciz "No targets\\r\\n"
pick:  .asciz "Sel (1-8 ESC): "
ask:   .asciz "Install to "
qm:    .asciz "? (y/N) "
wr:    .asciz "Writing...\\r\\n"
dmsg:  .asciz "Done! Reboot\\r\\n"
wemsg: .asciz "Wr err "
.align 2
kdap:
    .byte 0x10,0x00
kdap_sectors:.word 0
    .word 0x0000,0x07E0
kdap_lba:   .quad 0
.align 16
gdt:   .quad 0
    .word 0xFFFF,0,0x9A00,0x00CF
    .word 0xFFFF,0,0x9200,0x00CF
gdt_desc:.word gdt_desc-gdt-1; .long gdt
ntgt:  .byte 0
tlist: .fill 8,1,0
kofs:  .word 0
ssz:   .word 0
ksz:   .word 0
target_dl:.byte 0
msg_cd: .asciz "CD boot\r\n"
cd_dl:  .byte 0
.end:
"""

def assemble_asm(src, entry, org):
    src_path = os.path.join(DIR, src)
    subprocess.run(["gcc","-m32","-c",src_path,"-o",src_path+".o"],
        check=True, capture_output=True)
    ld_path = src_path+".ld"
    with open(ld_path,"w") as f:
        f.write('OUTPUT_FORMAT(elf32-i386)\nOUTPUT_ARCH(i386)\nENTRY(%s)\n' % entry)
        f.write('SECTIONS { . = 0x%X; .text : {*(.text)} .data : {*(.data)} ' % org)
        f.write('.rodata : {*(.rodata)} /DISCARD/ : {*(.eh_frame)*(.comment)*(.note*)} }\n')
    subprocess.run(["ld","-m","elf_i386","-T",ld_path,"-o",
        src_path+".elf",src_path+".o"], check=True, capture_output=True)
    subprocess.run(["objcopy","-O","binary",src_path+".elf",src_path+".bin"],
        check=True, capture_output=True)
    for fn in [src+".o", src+".ld", src+".elf"]:
        p = os.path.join(DIR, fn)
        if os.path.exists(p): os.remove(p)
    with open(src_path+".bin","rb") as f: data = f.read()
    os.remove(src_path+".bin")
    return data

def patch_dap(data, segment_hi):
    for i in range(len(data)-8):
        if data[i]==0x10 and data[i+1]==0x00 and data[i+7]==segment_hi:
            return i
    return -1

def build():
    img_size = 2048 * 1024 * 1024
    kernel_file = os.path.join(DIR, "kernel.bin")
    if not os.path.exists(kernel_file):
        src = os.path.join(DIR, "..", "boswebb", "bos_big.iso")
        if not os.path.exists(src):
            print("ERROR: bos_big.iso not found in ~/boswebb/")
            sys.exit(1)
        print("Extracting kernel from bos_big.iso...")
        with open(src, "rb") as f:
            boot = f.read(512)
            with open(kernel_file, "wb") as kf:
                kf.write(f.read(boot[508] * 512))
    with open(kernel_file, "rb") as f:
        kernel = f.read()
    ks = (len(kernel) + 511) // 512

    # 1) Assemble USB boot sector (loads stage2 from sector 1)
    print("[1/5] USB boot sector...")
    src_s = os.path.join(DIR, ".boot.S")
    with open(src_s, "w") as f: f.write(BOOT_ASM)
    boot = bytearray(assemble_asm(".boot.S", "_start", 0x7C00))

    # 2) Assemble target boot sector (kernel-only, for installed disks)
    print("[2/5] Target boot sector (kernel-only)...")
    src_s = os.path.join(DIR, ".target.S")
    with open(src_s, "w") as f: f.write(TARGET_BOOT_ASM)
    target_boot = bytearray(assemble_asm(".target.S", "_start", 0x7C00))

    # Patch target_boot values (byte 67 skipped — would clobber code; 508 = kernel sectors byte for compat)
    target_boot[508] = ks
    di = patch_dap(target_boot, 0x07)
    if di >= 0:
        struct.pack_into("<H", target_boot, di+2, ks)

    # 3) Assemble stage2 installer
    print("[3/5] Stage2 installer...")
    byte_lines = []
    for i in range(0, len(target_boot), 16):
        chunk = target_boot[i:i+16]
        byte_lines.append("    .byte " + ",".join(f"0x{b:02X}" for b in chunk))
    full_stage2 = STAGE2_ASM + "\n.align 4\ntarget_boot_blob:\n" + "\n".join(byte_lines) + "\n"
    src_s = os.path.join(DIR, ".stage2.S")
    with open(src_s, "w") as f: f.write(full_stage2)
    stage2 = bytearray(assemble_asm(".stage2.S", "_start", 0x6000))
    sz = (len(stage2) + 511) // 512
    kl = 1 + sz

    # Patch boot sector (only byte 508 for kernel compat; byte 67 skipped - would clobber int 0x13)
    boot[508] = ks
    struct.pack_into("<H", boot, 500, kl)
    struct.pack_into("<H", boot, 502, sz)
    struct.pack_into("<H", boot, 504, ks)
    i = patch_dap(boot, 0x06)
    if i < 0: raise RuntimeError("boot DAP not found")
    struct.pack_into("<H", boot, i+2, sz)

    fs_off = 1 + sz + ks
    fs_start = fs_off * 512
    fs_blocks = (img_size - fs_start) // 4096
    print(f"[4/5] ext4 at sector {fs_off} ({fs_blocks} blocks)...")
    fs_img = os.path.join(DIR, ".fs.img")
    subprocess.run(["mkfs.ext4","-F","-b","4096",
        "-O","^has_journal,^resize_inode,^dir_index,^metadata_csum,^64bit",
        "-E","nodiscard", fs_img, str(fs_blocks)], check=True, capture_output=True)

    print(f"[5/5] Writing bos.img ({img_size//1024//1024} MB)...")
    out = os.path.join(DIR, "bos.img")
    with open(out, "wb") as f:
        f.truncate(img_size)
        f.write(boot)
        f.write(stage2)
        f.write(kernel)
        f.seek(fs_start)
        with open(fs_img, "rb") as ef:
            shutil.copyfileobj(ef, f)
    for s in [".boot.S",".target.S",".stage2.S"]:
        p = os.path.join(DIR, s)
        if os.path.exists(p): os.remove(p)
    # Also create bootable ISO
    print("Creating bos.iso...")
    for fx in [".boot.S",".target.S",".stage2.S"]:
        p = os.path.join(DIR, fx)
        if os.path.exists(p): os.remove(p)
    boot_bin = os.path.join(DIR, "boot.bin")
    with open(boot_bin, "wb") as f: f.write(boot)
    s2_iso = os.path.join(DIR, "stage2.bin")
    with open(s2_iso, "wb") as f: f.write(stage2)
    iso_path = os.path.join(DIR, "bos.iso")
    subprocess.run(["xorriso","-as","mkisofs",
        "-b","stage2.bin","-no-emul-boot","-boot-load-size","3",
        "-o", iso_path, s2_iso, kernel_file],
        check=True, capture_output=True)
    # Locate and preserve boot catalog, boot image, and kernel data
    with open(iso_path, "rb") as f:
        iso_data = f.read()
    saves = {}
    for off in range(17 * 2048, min(len(iso_data), 100 * 2048), 2048):
        v = iso_data[off:off+32]
        if v[0] == 1 and v[30:32] == b'\x55\xaa':
            saves["bc"] = (off, iso_data[off:off+2048])
        if iso_data[off:off+4] == b'\x31\xc0\x8e\xd8':
            saves["bi"] = (off, iso_data[off:off+2048])
    with open(kernel_file, "rb") as kf:
        kd = kf.read()
    for off in range(17 * 2048, min(len(iso_data), 100 * 2048), 2048):
        if iso_data[off:off+8] == kd[:8]:
            saves["kern"] = (off, kd)
            break
    if len(saves) < 3:
        print("WARNING: could not locate all ISO structures", list(saves.keys()))
    # Pad ISO to img_size (sparse)
    with open(iso_path, "ab") as f:
        f.truncate(img_size)
    # Inject ext4 at offset 56320 (LBA 110 * 512) so kernel can mount it
    print("Injecting ext4 into bos.iso...")
    with open(iso_path, "r+b") as f:
        f.seek(fs_start)
        with open(fs_img, "rb") as ef:
            shutil.copyfileobj(ef, f)
    # Restore preserved boot structures (overwritten by ext4 injection)
    for name, (off, saved) in saves.items():
        with open(iso_path, "r+b") as f:
            f.seek(off)
            f.write(saved)
    # Also build retrob.iso if retrob kernel exists
    retrob_img_path = os.path.join(DIR, "retrob.img")
    if os.path.exists(retrob_img_path):
        print("Creating retrob.iso...")
        retrob_kernel_file = os.path.join(DIR, "retrob_kernel.bin")
        with open(retrob_img_path, "rb") as r:
            r.seek(512)
            retrob_kernel = r.read(54272)
        with open(retrob_kernel_file, "wb") as f:
            f.write(retrob_kernel)
        retrob_iso = os.path.join(DIR, "retrob.iso")
        subprocess.run(["xorriso","-as","mkisofs",
            "-b","stage2.bin","-no-emul-boot","-boot-load-size","3",
            "-o", retrob_iso, s2_iso, retrob_kernel_file],
            check=True, capture_output=True)
        os.remove(retrob_kernel_file)
        # Preserve and inject ext4 for retrob.iso too
        with open(retrob_iso, "rb") as f:
            iso_data = f.read()
        rsaves = {}
        for off in range(17 * 2048, min(len(iso_data), 100 * 2048), 2048):
            v = iso_data[off:off+32]
            if v[0] == 1 and v[30:32] == b'\x55\xaa':
                rsaves["bc"] = (off, iso_data[off:off+2048])
            if iso_data[off:off+4] == b'\x31\xc0\x8e\xd8':
                rsaves["bi"] = (off, iso_data[off:off+2048])
        for off in range(17 * 2048, min(len(iso_data), 100 * 2048), 2048):
            if iso_data[off:off+8] == retrob_kernel[:8]:
                rsaves["kern"] = (off, retrob_kernel)
                break
        with open(retrob_iso, "ab") as f:
            f.truncate(img_size)
        print("Injecting ext4 into retrob.iso...")
        with open(retrob_iso, "r+b") as f:
            f.seek(fs_start)
            with open(fs_img, "rb") as ef:
                shutil.copyfileobj(ef, f)
        for name, (off, saved) in rsaves.items():
            with open(retrob_iso, "r+b") as f:
                f.seek(off)
                f.write(saved)
    os.remove(fs_img)
    os.remove(s2_iso)
    os.remove(boot_bin)
    print(f"Done! stage2={sz}sect kernel_lba={kl} kernel={ks}sect")
    print("qemu-system-x86_64 -cdrom bos.iso")

def serve():
    wd = os.path.join(DIR, "..", "boswebb")
    if not os.path.isdir(wd): wd = DIR
    os.chdir(wd)
    print(f"Serving {wd} on :9876")
    subprocess.Popen(["python3","-m","http.server","9876"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cf = os.path.join(wd, "cloudflared")
    if os.path.isfile(cf):
        subprocess.Popen([cf,"tunnel","--url","http://localhost:9876"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("boswebb at http://localhost:9876")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve()
    else:
        build()
