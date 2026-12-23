NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/dma.rel $(OBJ_DIR)/src/poly.rel
.PHONY: all
all: bin/sillage.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/tables.h src/font.h src/son.h src/son.inc src/z80img.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/sillage.ngc: $(OBJS) ngpc.lcf Makefile build/colt.bin build/pre.bin build/titre.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 SILLAGE
	$(PYTHON) tools/pad.py bin/main.ngc 8 bin/sillage.ngc
	$(PYTHON) tools/put_blob.py build/colt.bin bin/sillage.ngc 0x10000
	$(PYTHON) tools/put_blob.py build/pre.bin bin/sillage.ngc 0x53000
	$(PYTHON) tools/put_blob.py build/titre.bin bin/sillage.ngc 0x8D000
