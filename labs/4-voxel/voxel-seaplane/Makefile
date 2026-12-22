NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
ROM = bin/voxel-seaplane.ngc
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/blit.rel $(OBJ_DIR)/src/masque.rel
.PHONY: all
all: $(ROM)
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/monde.h src/perso.h src/son.h src/son.inc src/font.h src/nuages.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
$(ROM): $(OBJS) ngpc.lcf Makefile build/tuiles.bin build/perso.bin build/occ.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 HYDRAVION
	$(PYTHON) tools/pad.py bin/main.ngc 16 $(ROM)
	$(PYTHON) tools/put_tex.py build/haut.bin $(ROM) 0x40000
	$(PYTHON) tools/put_tex.py build/carte.bin $(ROM) 0x50000
	$(PYTHON) tools/put_tex.py build/pal.bin $(ROM) 0x58000
	$(PYTHON) tools/put_tex.py build/perso.bin $(ROM) 0x60000
	$(PYTHON) tools/put_tex.py build/occ.bin $(ROM) 0x80000
	$(PYTHON) tools/put_tex.py build/tuiles.bin $(ROM) 0x1C0000
	$(PYTHON) tools/put_tex.py build/chemins.bin $(ROM) 0x100000
