"""Source-only regression checks: NOT Kotlin compilation or Android device testing."""
import re
import unittest
from pathlib import Path
from zipfile import ZipFile

D=Path(__file__).resolve().parents[1]/"app/src/main/java/com/margin/reader"

class StabilityChecks(unittest.TestCase):
    def text(self,name): return (D/name).read_text()
    def test_pdf_margin_has_no_reserved_gutter(self):
        s=self.text("PageScrollView.kt")
        self.assertNotRegex(s,r"val gutter\s*=")
        self.assertIn("val x = sx(pr[p * 4 + 2]) - r",s)
        self.assertIn("W / cw",s)
        self.assertIn("Navigation overlays must never resize",s)
        self.assertIn("top + cell * step",s)
    def test_arrow_is_property_not_purged_kind(self):
        # The old separate callout kind stays purged; the arrow is now a property
        # of the existing note / text box (MgnArrow on notes, Obj JSON on text boxes).
        for name in ("ReaderActivity.kt","PageScrollView.kt","PdfEngine.kt","Art.kt","Store.kt","SettingsActivity.kt"):
            s=self.text(name)
            self.assertNotRegex(s,r"(?i)callout",name)
            self.assertNotIn("CALLOUT_UI_ENABLED",s)
            self.assertNotIn("MgnCallout",s)
            self.assertNotIn("ic_callout",s)
        self.assertNotIn("Obj.CALLOUT",self.text("Art.kt"))
        self.assertNotIn("Obj.NOTE_ARROW",self.text("Art.kt"))
        e=self.text("PdfEngine.kt")
        self.assertIn('"MgnArrow"',e)
        self.assertIn("fun setArrow(",e)
        # Moving an object moves its arrow geometry too (the old tip stayed behind).
        self.assertIn("o.elbowX += dx",e)
        self.assertIn("ar.tx += dx",e)
        a=self.text("Art.kt")
        # The saved appearance covers the arrow, not just the box.
        self.assertIn("fun drawArrow(",a)
        self.assertIn("r.union(tp[0], tp[1])",a)
        p=self.text("PageScrollView.kt")
        # Elbow handle is hit-tested first (touch order: elbow, then target).
        self.assertIn("dragging = 15; editArrow = ar0.copy()",p)
        self.assertIn("dragging = 16; editArrow = ar0.copy()",p)
        # Objects are still fitted on save.
        self.assertIn("if (o.isText || o.kind == Obj.STAMP) Art.fit(o)",e)
    def test_rotation_geometry(self):
        s=self.text("ReaderActivity.kt")
        r=s[s.index("override fun onConfigurationChanged"):s.index("override fun onTrimMemory")]
        self.assertIn("applyBarGeometry()",r)
        self.assertIn("OnGlobalLayoutListener",r)
        self.assertNotIn("closePanel()",r)
        self.assertIn("bottomBar.animate().cancel()",r)
    def test_save_barrier(self):
        s=self.text("ReaderActivity.kt")
        r=s[s.index("private fun saveDoc("):s.index("private fun saveProblem")]
        self.assertIn("d.saveWaiters.add(done)",r)
        self.assertIn("e.pendingEdits",r)
        self.assertIn("if (d.saveAgain || e.dirty || e.pendingEdits",r)
        self.assertNotIn("done?.invoke(err)",r)
        self.assertIn("waiters.forEach { it(err) }",r)
        e=self.text("PdfEngine.kt")
        self.assertNotIn("Job(if (first)",e)
        self.assertIn("mutationCount.incrementAndGet()",e)
        self.assertIn("finally { mutationCount.decrementAndGet() }",e)
        self.assertIn("saveAndClose",e)
    def test_snapshot_export(self):
        # No Export-PDF-copy flow any more (notebooks autosave and sync to the
        # chosen folder); Share PDF still snapshots through the verified writer.
        s=self.text("ReaderActivity.kt")
        self.assertNotIn("pendingNotebookExport",s)
        self.assertNotIn("Export PDF copy",s)
        self.assertIn("e.snapshotSaved",s)
        n=self.text("Notebooks.kt")
        self.assertIn("fun writeVerified",n)
        self.assertIn('MessageDigest.getInstance("SHA-256")',n)
        self.assertIn("publicExecutor",n)
        self.assertIn("snapshotClosed",n)
    def test_atomic_full_save_and_close(self):
        s=self.text("PdfEngine.kt")
        self.assertIn("Os.rename(tmp.absolutePath,notebook.absolutePath)",s)
        self.assertIn("Notebooks.verifyPdf(tmp)",s)
        self.assertIn("notebookLock?.release()",s)
        self.assertIn("notebookLocks.computeIfAbsent",s)
        r=self.text("ReaderActivity.kt")
        self.assertIn("e.saveAndClose(d.notebookId)",r)
        self.assertIn("e.close { closed() }",r)
    def test_annotation_gesture_navigation_handoff(self):
        s=self.text("PageScrollView.kt")
        self.assertIn("private var annotationGesture = false",s)
        self.assertIn("private var suppressGestureTap = false",s)
        self.assertIn("annotationGesture && !multiTouch",s)
        self.assertIn("// Always feed the full pointer sequence to both detectors.",s)
        touch=s[s.index("override fun onTouchEvent(ev: MotionEvent): Boolean {"):s.index("/** The notes known for a page")]
        self.assertIn("scales.onTouchEvent(ev)",touch)
        self.assertIn("gestures.onTouchEvent(ev)",touch)
        self.assertNotIn("ownMove(ev); return true",touch)

    def test_annotation_preview_text_is_bounded(self):
        s=self.text("ReaderActivity.kt")
        self.assertIn("val textLimit = maxOf(Ui.dp(c, 64f), (h * 0.3f).toInt())",s)
        self.assertIn("View.MeasureSpec.AT_MOST",s)
        self.assertIn("FrameLayout.LayoutParams(w, h)",s)
        self.assertNotIn("frame.post {",s[s.index("private fun showViewer"):s.index("private fun savePicture")])

    def test_notebook_ui_redesign(self):
        # Reimagined notebook UI: one bar inside the pane, book bar never swaps,
        # no Type button (Settings governs typing), add-page in the lower bar,
        # conditional hide button, trimmed menu, storage folder in Settings.
        r=self.text("ReaderActivity.kt")
        self.assertNotIn("notebookTop",r)
        self.assertIn("bookTop.visibility = View.VISIBLE",r)
        self.assertIn("bookTop = top",r)
        pane=r[r.index("private fun buildNotebookPane()"):r.index("private fun placeNotebookPane()")]
        self.assertIn("setOnClickListener { switchNotebook() }",pane)
        self.assertIn("nbHideBtn.visibility = if (!noteFloat) View.VISIBLE else View.GONE",r)
        self.assertIn('"Close notebook"',pane)
        self.assertIn("Add page after current page",pane)
        self.assertNotIn('"Resize',pane)
        self.assertNotIn("noteTypeButton",r)
        self.assertNotIn("updateNotebookTyping",r)
        self.assertIn("!Store.directTyping(this)",r)
        self.assertIn("private fun activateNotebook()",r)
        self.assertIn("if (have.opened) { activateNotebook(); then?.invoke() }",r)
        self.assertIn("background = Ui.round(Ui.PANEL, Ui.dpf(c, 16f), Ui.dp(c, 1f), Ui.LINE)",r)
        self.assertIn("android.view.ViewOutlineProvider.BACKGROUND",r)
        self.assertIn("clipToOutline = true",r)
        self.assertIn("val edge = Ui.dpf(this, 12f)",r)
        self.assertIn("Choose a notebook for this book",r)
        self.assertIn("Current notebook",r)
        self.assertIn("Create notebook in subject…",r)
        self.assertIn("Delete notebook…",r)
        self.assertIn("Notebook settings",r)
        self.assertIn("Search in notebook",r)
        self.assertNotIn("(this session)",r)
        self.assertNotIn("Save & close",r)
        self.assertIn("private fun deleteNotebook(nb: Store.Notebook)",r)
        self.assertIn("private object NotebookMotion",r)
        self.assertNotIn("fun dock(",r)
        self.assertIn("android.provider.Settings.Global.ANIMATOR_DURATION_SCALE",r)
        panel=r[r.index("private fun openPanel("):r.index("private fun closePanel()")]
        self.assertNotIn("hideNotebook",panel)
        self.assertIn("panel.bringToFront()",panel)
        self.assertIn("if (notesOpen()) { hideNotebook(); return }",r)
        self.assertIn("PLACE_BOTTOM",r)
        self.assertIn('"Dock below"',r)
        st=self.text("Store.kt")
        self.assertIn("fun notebookPlacement",st)
        self.assertIn("fun dockBottomHeight",st)
        menu=r[r.index("private fun notebookMenu("):r.index("private fun deleteNotebook(")]
        self.assertNotIn("Layout…",menu)
        self.assertNotIn("Contents / Notes panel",menu)
        self.assertNotIn("Choose SD card",menu)
        self.assertIn("widthPixels >= Ui.dp(this, 480f)",menu)
        s=self.text("SettingsActivity.kt")
        self.assertIn("private fun notebookCard()",s)
        self.assertIn("ACTION_OPEN_DOCUMENT_TREE",s)
        self.assertIn("fun dropMarksFor(ctx: Context, id: String)",self.text("Store.kt"))

    def test_annotation_colours_live_on_the_tool_strip(self):
        # Colours are edited in the reader: tap the selected dot again (or hold any dot)
        # opens the picker with instant apply. Settings carries no colour editing,
        # colour sets or colour names anymore (user decision, ANNOTATION_COLORS_PLAN §0).
        s=self.text("SettingsActivity.kt")
        self.assertEqual(s.count("private fun annotationToolsSection()"),1)
        self.assertIn("Colours are edited in the reader",s)
        self.assertNotIn("Save as favourite",s)
        self.assertNotIn("Colour sets",s)
        self.assertNotIn("private fun setChip(",s)
        self.assertNotIn("private fun saveFavourite(",s)
        r=self.text("ReaderActivity.kt")
        self.assertIn("private fun editSlotColour(i: Int)",r)
        self.assertIn("applyOnSwatch = true",r)
        self.assertIn("if (enabled && i == sel) { editSlotColour(i); return@setOnClickListener }",r)
        self.assertIn("setOnLongClickListener { editSlotColour(i); true }",r)
        self.assertIn("Store.setColours(c, all)",r)
        sh=self.text("Sheets.kt")
        self.assertIn("applyOnSwatch: Boolean = false",sh)
        self.assertIn("if (applyOnSwatch) { done(chosen); dlg?.dismiss() }",sh)

    def test_settings_single_build_and_tools_save(self):
        # One fixed section order for every entry point (About last); opening from a
        # notebook scrolls to Notebooks instead of using a second copy of the screen.
        s=self.text("SettingsActivity.kt")
        self.assertEqual(s.count("private fun build()"),1)
        order=[s.index("body.addView(annotationToolsSection())"),s.index("body.addView(readingSection())"),
               s.index('header("NOTEBOOKS")'),s.index("body.addView(toolsSection())"),
               s.index("body.addView(librarySection())"),s.index("body.addView(libraryDisplaySection())"),
               s.index("body.addView(aboutSection())")]
        self.assertEqual(order,sorted(order))
        self.assertIn("smoothScrollTo",s)
        self.assertIn("notebookScrolled",s)
        self.assertIn("Default page colour for PDFs opened for the first time",s)
        self.assertIn("Store.setDefaultColour(c, it)",s)
        self.assertIn("Store.largeFolderText(c)",s)
        self.assertIn("Long-press text:",s)
        # Reading is one card under the standard header (no loose controls).
        r=s[s.index("private fun readingSection()"):s.index("private fun toolsSection()")]
        self.assertIn('header("READING")',r)
        self.assertIn("Store.setMarginMarkers(c, it)",r)
        # Customize Tools: Done persists all three surfaces; Cancel discards.
        t=self.text("Tools.kt")
        self.assertIn("bar.save(c, bar.cur); text.save(c, text.cur); empty.save(c, empty.cur)",t)
        self.assertIn('"Cancel"',t)
        # Dead arranger removed.
        self.assertNotIn("fun arrange(",self.text("Sheets.kt"))

    def test_annotation_colours_phase2(self):
        st=self.text("Store.kt")
        self.assertIn("fun toolCustomColour(",st)
        self.assertIn("fun toolUseCustom(",st)
        self.assertIn("class MarkerStyle(",st)
        self.assertIn("class NoteStyle(",st)
        self.assertIn("fun recentColours(",st)
        self.assertIn("fun favouriteColours(",st)
        self.assertIn('o.optInt("rgb", 0)',st)
        r=self.text("ReaderActivity.kt")
        self.assertIn("private fun editCustomColour(key: String)",r)
        self.assertIn("Store.toolUseCustom(this, tool)",r)
        self.assertIn("private fun markerStyleChip(",r)
        self.assertIn("private fun noteStyleChip(",r)
        self.assertIn("Store.setMarkerStyles(c, l.takeLast(6))",r)
        self.assertIn("Store.setNoteStyles(c, l.takeLast(6))",r)
        self.assertIn("editColour = { i -> editSlotColour(i) }",r)
        sh=self.text("Sheets.kt")
        self.assertIn("Store.favouriteColours(c)",sh)
        self.assertIn("Store.recentColours(c)",sh)
        np=self.text("NotePopover.kt")
        self.assertIn("val editColour: ((Int) -> Unit)? = null",np)
        self.assertIn("selColourIdx",np)

    def test_drawables_exist(self):
        res=D.parents[3]/"res"
        found={f.stem for f in res.glob("drawable*/*")}
        for f in D.glob("*.kt"):
            refs=set(re.findall(r"(?<!android\.)R\.drawable\.(\w+)",f.read_text()))
            self.assertEqual(refs-found,set(),f.name)

if __name__=="__main__":
    unittest.main(verbosity=2)
