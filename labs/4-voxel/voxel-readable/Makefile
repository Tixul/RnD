NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
ROM = bin/voxel-readable.ngc
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/vox.rel $(OBJ_DIR)/src/util.rel $(OBJ_DIR)/src/decor.rel
.PHONY: all
all: $(ROM)
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/data.h src/son.h src/son.inc src/jeu.inc src/menu.inc
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
$(ROM): $(OBJS) ngpc.lcf Makefile build/ile0.bin build/ile1.bin build/vagues.bin build/page1.bin build/page2.bin build/rows.bin build/objets.bin build/joueur.bin build/decor.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 VOLTIGE
	$(PYTHON) tools/pad.py bin/main.ngc 8 $(ROM)
	$(PYTHON) tools/put_tex.py build/ile0.bin $(ROM) 0x10000
	$(PYTHON) tools/put_tex.py build/ile1.bin $(ROM) 0x40000
	$(PYTHON) tools/put_tex.py build/page2.bin $(ROM) 0xC0000
	$(PYTHON) tools/put_tex.py build/vagues.bin $(ROM) 0x70000
	$(PYTHON) tools/put_tex.py build/page1.bin $(ROM) 0xD0000
	$(PYTHON) tools/put_tex.py build/rows.bin $(ROM) 0xE0000
	$(PYTHON) tools/put_tex.py build/objets.bin $(ROM) 0xE2000
	$(PYTHON) tools/put_tex.py build/joueur.bin $(ROM) 0xE5000
	$(PYTHON) tools/put_tex.py build/decor.bin $(ROM) 0xE6000
