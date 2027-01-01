## Game labels typed in the game: the "Game Labels" tab of the Options screen
# XANA: 01-01-2027 Game labels typed in the game (Claude)
#
# Series, Season, Match and the scope of the seed for the next new
# single-player game. CvOptionsScreen.py draws the tab through drawTab, and
# the EXE calls the tab's callbacks in
# EntryPoints/CvOptionsScreenCallbackInterface.py, which hand each call on to
# the functions at the end of this file.
#
# The DLL keeps everything (CyGame.applyGameLabels and the five functions
# beside it): this file only shows what the DLL has and passes on what is
# typed.
#
# The file is written in what Python 2.4 (the game) and Python 3 (the host
# tests, which read it and run it against stand-ins) have in common. Nothing
# of the game is asked when the file is imported: every text and every value
# is looked up when the tab is drawn.

from CvPythonExtensions import *
import CvUtil

# The module of the callbacks: the one that the stock tabs of the Options
# screen use
CALLBACK_MODULE = "CvOptionsScreenCallbackInterface"
# The row of buttons at the foot of a tab. Every tab of the Options screen has
# a box of this name, and CvOptionsScreen.attachExitButton attaches the Exit
# button to the one that was made last.
LOWER_BOX = "LowerHBox"

# The labels, by the numbers that CyGame has for them: 0 the Series, 1 the
# Season, 2 the Match
NUM_LABELS = 3
# Where a value comes from, by the numbers that CyGame has for the sources
SOURCE_XML = 0			# what the XML says
SOURCE_WAITING = 1		# what waits for the next new game, or else what the XML says
SOURCE_LAST_USED = 2	# what was applied last in this session
SOURCE_RECORD = 3		# what the running game is recorded with
# The scopes of a seed. The place of an entry in the drop-down is the number
# of its scope (Seed::ScopeTypes in CvSeedData.h): 0 SEASON, 1 SERIES, 2 ALL.
NUM_SCOPES = 3

# The texts of the tab (Assets/XML/Text/CIV4GameText_GameLabels.xml)
LABEL_KEYS = (
	"TXT_KEY_GAME_LABELS_SERIES",
	"TXT_KEY_GAME_LABELS_SEASON",
	"TXT_KEY_GAME_LABELS_MATCH",
)
KEY_SCOPE = "TXT_KEY_GAME_LABELS_SCOPE"
SCOPE_KEYS = (
	"TXT_KEY_GAME_LABELS_SCOPE_SEASON",
	"TXT_KEY_GAME_LABELS_SCOPE_SERIES",
	"TXT_KEY_GAME_LABELS_SCOPE_ALL",
)
# The hint, a short line each: a label of a tab control does not break a long
# line
HINT_KEYS = (
	"TXT_KEY_GAME_LABELS_HINT_NONE",
	"TXT_KEY_GAME_LABELS_HINT_LETTERS",
	"TXT_KEY_GAME_LABELS_HINT_ASCII",
)
KEY_APPLY = "TXT_KEY_GAME_LABELS_APPLY"
KEY_LAST_USED = "TXT_KEY_GAME_LABELS_LAST_USED"
KEY_XML_DEFAULTS = "TXT_KEY_GAME_LABELS_XML_DEFAULTS"
# What the status line can say
KEY_NONE_WAITING = "TXT_KEY_GAME_LABELS_STATUS_NONE"
KEY_WAITING = "TXT_KEY_GAME_LABELS_STATUS_WAITING"
KEY_APPLIED = "TXT_KEY_GAME_LABELS_STATUS_APPLIED"
KEY_ADJUSTED = "TXT_KEY_GAME_LABELS_STATUS_ADJUSTED"
KEY_SHOWS_LAST = "TXT_KEY_GAME_LABELS_STATUS_LAST_USED"
KEY_NO_LAST = "TXT_KEY_GAME_LABELS_STATUS_NO_LAST"
KEY_READ_ONLY = "TXT_KEY_GAME_LABELS_STATUS_READ_ONLY"
KEY_FAILED = "TXT_KEY_GAME_LABELS_STATUS_FAILED"
# What became of the labels that a game was last to get, by the number that
# CyGame.getGameLabelOutcome gives (SQLGameLabels::OutcomeTypes in
# CvSQLStructs.h). For 0 there is nothing to tell. The DLL keeps the number
# until the next Apply, or until a game takes or loses labels again; a game
# that takes the XML values in between leaves it as it is. So the texts tell
# what became of the labels, and none of them speaks of "the last game".
OUTCOME_KEYS = (
	"",
	"TXT_KEY_GAME_LABELS_OUTCOME_USED_TYPED",
	"TXT_KEY_GAME_LABELS_OUTCOME_USED_KEPT",
	"TXT_KEY_GAME_LABELS_OUTCOME_NO_DATABASE",
	"TXT_KEY_GAME_LABELS_OUTCOME_NOT_RUNNING",
	"TXT_KEY_GAME_LABELS_OUTCOME_NOT_REGISTERED",
)
STATUS_KEYS = (
	KEY_NONE_WAITING, KEY_WAITING, KEY_APPLIED, KEY_ADJUSTED, KEY_SHOWS_LAST,
	KEY_NO_LAST, KEY_READ_ONLY, KEY_FAILED,
)
BUTTON_KEYS = (KEY_APPLY, KEY_LAST_USED, KEY_XML_DEFAULTS)


def isEditable():
	"""Whether labels can be typed now: at the main menu, and nowhere else.
	This is the test that the callbacks of the Options screen make
	(restartPopup in CvOptionsScreenCallbackInterface.py). Whether a game has
	been set up is no test for it: that stays true once a game was played."""
	if CyInterface().isInMainMenu():
		return True
	return False

def lookUpTexts():
	"Every text of the tab in the player's language, by its key"
	texts = {}
	for szKey in LABEL_KEYS + (KEY_SCOPE,) + SCOPE_KEYS + HINT_KEYS + BUTTON_KEYS + STATUS_KEYS + OUTCOME_KEYS[1:]:
		texts[szKey] = CyTranslator().getText(szKey, ())
	return texts

def readLabels(iSource):
	"Series, Season and Match from one source, as the DLL gives them"
	labels = []
	for iLabel in range(NUM_LABELS):
		labels.append(CyGame().getGameLabel(iLabel, iSource))
	return labels

def scopeIndex(iScope):
	"""The entry of the drop-down for a scope. A number that is no scope
	counts as the first entry, SEASON, as it does in the DLL."""
	iScope = int(iScope)
	if iScope < 0 or iScope >= NUM_SCOPES:
		return 0
	return iScope

def waitingKey():
	"The key of the text that says whether labels wait for the next new game"
	if CyGame().isGameLabelsPending():
		return KEY_WAITING
	return KEY_NONE_WAITING

def outcomeText(texts):
	"""What became of the labels that a game was last to get, as the DLL
	tells it now; empty text if there is nothing to tell."""
	iOutcome = CyGame().getGameLabelOutcome()
	if 0 < iOutcome < len(OUTCOME_KEYS):
		return texts[OUTCOME_KEYS[iOutcome]]
	return ""

def toText(szText):
	"""What an edit box holds, as unicode text. Which type the tab control
	gives is not known: a str is read as Latin-1 (CvUtil does that), and
	unicode text stays as it is. Raises for anything that is no text."""
	szText = CvUtil.convertToUnicode(szText)
	# (Empty unicode text in front leaves unicode text as it is, and nothing
	# but text can be joined to it)
	return CvUtil.convertToUnicode("") + szText

def logFailure(szWhere):
	"""A line for PythonDbg.log about the exception that was caught last,
	with its traceback. Never raises."""
	try:
		import traceback
		CvUtil.pyPrint("CvGameLabelsScreen, " + szWhere + ": " + traceback.format_exc())
	except:
		pass

def showFailure(szText):
	"""A message box that says that the work of a button failed (the status
	line says so as well). Never raises."""
	try:
		import Popup
		popup = Popup.PyPopup()
		popup.setHeaderString("")
		popup.setBodyString(szText)
		popup.launch()
	except:
		logFailure("showFailure")


class CvGameLabelsScreen:
	"The Game Labels tab of the Options screen"

	def __init__(self):
		# (Plain values only: the module's one object can be made before a
		# tab is drawn, and before there is a game to ask)
		self.tab = None			# the tab control that was drawn last
		self.szPrefix = ""		# what the names of that tab's widgets begin with
		self.bEditable = False	# whether that tab takes input
		self.iScope = 0			# the entry that its drop-down shows: a drop-down cannot be asked
		self.bOutcomeLine = False	# whether it has a line about what became of the labels
		self.texts = {}			# its texts in the player's language, by their keys

	def editName(self, iLabel):
		"The name of the edit box of a label"
		return self.szPrefix + "Edit" + str(iLabel)

	def scopeName(self):
		"The name of the scope's drop-down (or of its box, in a running game)"
		return self.szPrefix + "Scope"

	def statusName(self):
		"The name of the status line"
		return self.szPrefix + "Status"

	def outcomeName(self):
		"The name of the line that tells what became of the labels"
		return self.szPrefix + "Outcome"

	def draw(self, tab, szForm, szPrefix):
		"""Draws the tab into the form szForm of the tab control tab. The
		names of its widgets begin with szPrefix, except for the row of
		buttons, LOWER_BOX, which is the last box that is made."""
		# Everything that the tab shows is asked for first: if the game
		# refuses an answer, nothing has been attached yet.
		texts = lookUpTexts()
		bEditable = isEditable()
		# At the main menu: what the next new game would get. In a running
		# game: what that game is recorded with.
		iSource = SOURCE_RECORD
		if bEditable:
			iSource = SOURCE_WAITING
		labels = readLabels(iSource)
		iScope = CyGame().getGameLabelScope(iSource)
		szStatus = texts[KEY_READ_ONLY]
		szOutcome = ""
		if bEditable:
			szStatus = texts[waitingKey()]
			szOutcome = outcomeText(texts)
		choices = ()
		for szKey in SCOPE_KEYS:
			choices = choices + (texts[szKey],)

		# From here on the module's object stands for this tab control
		self.tab = tab
		self.szPrefix = szPrefix
		self.bEditable = bEditable
		self.bOutcomeLine = (len(szOutcome) > 0)
		self.texts = texts

		szVBox = szPrefix + "VBox"
		tab.attachVBox(szForm, szVBox)

		szPanel = szPrefix + "Panel"
		tab.attachPanel(szVBox, szPanel)
		tab.setStyle(szPanel, "Panel_Tan15_Style")
		tab.setLayoutFlag(szPanel, "LAYOUT_SIZE_HEXPANDING")
		tab.setLayoutFlag(szPanel, "LAYOUT_SIZE_VEXPANDING")

		szScroll = szPrefix + "ScrollPanel"
		tab.attachScrollPanel(szPanel, szScroll)
		tab.setLayoutFlag(szScroll, "LAYOUT_SIZE_HEXPANDING")
		tab.setLayoutFlag(szScroll, "LAYOUT_SIZE_VEXPANDING")

		szColumn = szPrefix + "Column"
		tab.attachVBox(szScroll, szColumn)
		tab.setLayoutFlag(szColumn, "LAYOUT_SIZE_HEXPANDING")

		# Series, Season, Match: a label and an edit box each
		for iLabel in range(NUM_LABELS):
			tab.attachLabel(szColumn, szPrefix + "Label" + str(iLabel), texts[LABEL_KEYS[iLabel]])
			self.attachBox(szColumn, self.editName(iLabel), labels[iLabel], bEditable)

		# The scope of the seed
		tab.attachLabel(szColumn, szPrefix + "ScopeLabel", texts[KEY_SCOPE])
		szWidgetName = self.scopeName()
		if bEditable:
			# A drop-down. The entry that it shows is kept here from now on.
			self.iScope = scopeIndex(iScope)
			tab.attachDropDown(szColumn, szWidgetName, szWidgetName, choices, CALLBACK_MODULE, "handleGameLabelsScopeDropdownInput", szWidgetName, self.iScope)
		else:
			# In a running game: the name of the game's scope in a box that
			# is switched off, and an empty box for a game that has none
			szScope = ""
			if 0 <= iScope < NUM_SCOPES:
				szScope = choices[iScope]
			self.attachBox(szColumn, szWidgetName, szScope, False)

		# The hint
		for iHint in range(len(HINT_KEYS)):
			tab.attachLabel(szColumn, szPrefix + "Hint" + str(iHint), texts[HINT_KEYS[iHint]])

		# The status line: a label whose text the buttons change (attachLine).
		# Under it, only if there is something to tell: what became of the
		# labels that a game was last to get.
		self.attachLine(szColumn, self.statusName(), szStatus)
		if self.bOutcomeLine:
			self.attachLine(szColumn, self.outcomeName(), szOutcome)

		# The row of buttons, as on the other tabs. CvOptionsScreen.py
		# attaches the Exit button to it.
		tab.attachHSeparator(szVBox, szPrefix + "ExitSeparator")
		tab.attachHBox(szVBox, LOWER_BOX)
		tab.setLayoutFlag(LOWER_BOX, "LAYOUT_HCENTER")
		if bEditable:
			szWidgetName = szPrefix + "ApplyButton"
			tab.attachButton(LOWER_BOX, szWidgetName, texts[KEY_APPLY], CALLBACK_MODULE, "handleGameLabelsApplyButtonInput", szWidgetName)
			szWidgetName = szPrefix + "LastUsedButton"
			tab.attachButton(LOWER_BOX, szWidgetName, texts[KEY_LAST_USED], CALLBACK_MODULE, "handleGameLabelsLastUsedButtonInput", szWidgetName)
			szWidgetName = szPrefix + "DefaultsButton"
			tab.attachButton(LOWER_BOX, szWidgetName, texts[KEY_XML_DEFAULTS], CALLBACK_MODULE, "handleGameLabelsDefaultsButtonInput", szWidgetName)

	def attachBox(self, szParent, szWidgetName, szText, bEnabled):
		"""An edit box. One that is switched off shows a value that cannot
		be changed here. (Typed text may hold characters that a label would
		read as markup; an edit box shows them as they are.)"""
		self.tab.attachEdit(szParent, szWidgetName, szText, CALLBACK_MODULE, "DummyCallback", szWidgetName)
		self.tab.setLayoutFlag(szWidgetName, "LAYOUT_SIZE_HPREFERREDEXPANDING")
		if not bEnabled:
			# (No stock screen switches a widget of a tab control off. A box
			# that cannot be switched off stays a box that can be typed into,
			# and nothing reads it: in a running game the tab has no button.)
			try:
				self.tab.setEnabled(szWidgetName, False)
			except:
				logFailure("attachBox, setEnabled")

	def attachLine(self, szParent, szWidgetName, szText):
		"""A line of text that the tab changes later: a label over the whole
		width, whose text setText replaces. (The stock WorldBuilder diplomacy
		screen does that with a label of its tab control. Only texts of the
		tab's own text file go here: a label would read markup in typed
		text.)"""
		self.tab.attachLabel(szParent, szWidgetName, szText)
		self.tab.setLayoutFlag(szWidgetName, "LAYOUT_SIZE_HEXPANDING")

	def setLine(self, szWidgetName, szText, szWhere):
		"""A line says szText. Never raises: a line that cannot be written
		is no reason to give up what a button has done."""
		try:
			self.tab.setText(szWidgetName, szText)
		except:
			logFailure(szWhere)

	def setStatus(self, szText):
		"The status line says szText"
		self.setLine(self.statusName(), szText, "setStatus")

	def showOutcome(self):
		"The line that tells what became of the labels, if the tab has one, says what the DLL tells now"
		if self.bOutcomeLine:
			self.setLine(self.outcomeName(), outcomeText(self.texts), "showOutcome")

	def showScope(self, iScope):
		"""The drop-down shows an entry, and the entry is kept here as the
		one that it shows."""
		self.tab.setValue(self.scopeName(), iScope)
		self.iScope = iScope

	def show(self, iSource):
		"""The three boxes and the drop-down show the values of one source.
		Returns the three labels."""
		labels = readLabels(iSource)
		iScope = scopeIndex(CyGame().getGameLabelScope(iSource))
		for iLabel in range(NUM_LABELS):
			self.tab.setText(self.editName(iLabel), labels[iLabel])
		self.showScope(iScope)
		return labels

	def begin(self):
		"""What every button does first. False if there is nothing for the
		button to do: the tab takes input at the main menu only. Otherwise
		the status line says "failed" from here on, until the button's work
		is done and says what has come of it: whatever goes wrong in
		between, the line does not tell of a success."""
		if self.tab is None:
			return False
		if not self.bEditable or not isEditable():
			self.setStatus(self.texts[KEY_READ_ONLY])
			return False
		self.setStatus(self.texts[KEY_FAILED])
		return True

	def fail(self, szWhere):
		"""The work of a button went wrong. Nothing is left waiting, so that
		the status line tells the truth about the next new game: it takes
		the XML values. Never raises."""
		logFailure(szWhere)
		try:
			CyGame().clearGameLabels()
		except:
			logFailure(szWhere + ", clearGameLabels")
		try:
			self.setStatus(self.texts[KEY_FAILED])
		except:
			logFailure(szWhere + ", status line")
		showFailure(self.texts.get(KEY_FAILED, ""))

	def onScope(self, argsList):
		"""The drop-down was changed: the entry that it shows now is kept
		here. If that fails, the entry that was kept before stays, and
		PythonDbg.log says why."""
		try:
			iValue, szName = argsList
			self.iScope = scopeIndex(iValue)
		except:
			logFailure("onScope")

	def onApply(self):
		"""Apply: the three boxes and the scope wait for the next new game.
		The boxes and the drop-down then show them as the DLL has stored
		them (a character that is not plain ASCII as a question mark, a
		long text cut, no blanks at the ends)."""
		try:
			if not self.begin():
				return
			typed = []
			for iLabel in range(NUM_LABELS):
				typed.append(toText(self.tab.getText(self.editName(iLabel))))
			CyGame().applyGameLabels(typed[0], typed[1], typed[2], self.iScope)
			if not CyGame().isGameLabelsPending():
				self.fail("onApply: nothing waits after applyGameLabels")
				return
			stored = self.show(SOURCE_WAITING)
			# (What was applied has not been to a game yet: the DLL has
			# nothing to tell any more)
			self.showOutcome()
			szKey = KEY_APPLIED
			for iLabel in range(NUM_LABELS):
				if stored[iLabel] != typed[iLabel]:
					szKey = KEY_ADJUSTED
			self.setStatus(self.texts[szKey])
		except:
			self.fail("onApply")

	def onLastUsed(self):
		"""Last used: the boxes and the drop-down show what was applied last
		in this session. Nothing else changes: it waits for a game only if
		it was waiting before, or once Apply is pressed."""
		try:
			if not self.begin():
				return
			if CyGame().getGameLabelScope(SOURCE_LAST_USED) < 0:
				# Nothing was applied yet: the boxes stay as they are
				self.setStatus(self.texts[KEY_NO_LAST])
				return
			self.show(SOURCE_LAST_USED)
			# (What waits, if anything does, is what was applied last)
			szKey = KEY_SHOWS_LAST
			if CyGame().isGameLabelsPending():
				szKey = KEY_WAITING
			self.setStatus(self.texts[szKey])
		except:
			self.fail("onLastUsed")

	def onDefaults(self):
		"""XML defaults: nothing waits for the next new game any more, and
		the boxes and the drop-down show what the XML says."""
		try:
			if not self.begin():
				return
			CyGame().clearGameLabels()
			if CyGame().isGameLabelsPending():
				self.fail("onDefaults: labels wait after clearGameLabels")
				return
			self.show(SOURCE_XML)
			self.setStatus(self.texts[KEY_NONE_WAITING])
		except:
			self.fail("onDefaults")


# The module's one object
g_screen = None

def getScreen():
	"""The module's one object. Every function below reaches the tab through
	it, and so a callback always talks to the tab control that was drawn
	last."""
	global g_screen
	if g_screen is None:
		g_screen = CvGameLabelsScreen()
	return g_screen

def drawTab(tab, szForm, szPrefix):
	"""Called by CvOptionsScreen.py, which has attached a tab item with the
	form szForm to the tab control tab. True if the whole tab has been
	drawn; its last box is then the row of buttons, LOWER_BOX, for the
	caller's Exit button. False if something went wrong: the caller then
	attaches nothing."""
	try:
		getScreen().draw(tab, szForm, szPrefix)
	except:
		logFailure("drawTab")
		return False
	return True

# What the callbacks in CvOptionsScreenCallbackInterface.py hand on

def handleScopeDropdownInput(argsList):
	getScreen().onScope(argsList)

def handleApplyButtonInput(argsList):
	getScreen().onApply()

def handleLastUsedButtonInput(argsList):
	getScreen().onLastUsed()

def handleDefaultsButtonInput(argsList):
	getScreen().onDefaults()
