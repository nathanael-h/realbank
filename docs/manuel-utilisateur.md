# RealBank — Manuel de l'utilisateur

RealBank gère vos comptes bancaires personnels sous Linux. C'est le successeur de **RealBank Mac** (Mac OS X) : il ouvre et modifie directement vos fichiers `.rbk`, sans conversion. Vous continuez à travailler comme avant : la même fenêtre de compte, les trois soldes Banque / Engagé / Prévu, les postes, les budgets, les opérations programmées.

*English version: [user-manual.md](user-manual.md).*

---

## Sommaire

1. [Installation et lancement](#1-installation-et-lancement)
2. [Récupérer vos comptes RealBank](#2-récupérer-vos-comptes-realbank)
3. [Les notions de base](#3-les-notions-de-base)
4. [La fenêtre du compte](#4-la-fenêtre-du-compte)
5. [Saisir et modifier des opérations](#5-saisir-et-modifier-des-opérations)
6. [Pointer ses opérations](#6-pointer-ses-opérations)
7. [Configurer le compte](#7-configurer-le-compte)
8. [Paramètres du compte, RIB](#8-paramètres-du-compte-rib)
9. [Chercher](#9-chercher)
10. [Balance des postes et graphiques](#10-balance-des-postes-et-graphiques)
11. [Importer, exporter, imprimer](#11-importer-exporter-imprimer)
12. [Remise de chèques](#12-remise-de-chèques)
13. [Utilitaires](#13-utilitaires)
14. [La fenêtre globale « Mes comptes »](#14-la-fenêtre-globale--mes-comptes-)
15. [Préférences](#15-préférences)
16. [Raccourcis clavier](#16-raccourcis-clavier)
17. [Sauvegardes et sécurité](#17-sauvegardes-et-sécurité)
18. [Différences avec RealBank](#18-différences-avec-realbank)
19. [Questions fréquentes](#19-questions-fréquentes)

---

## 1. Installation et lancement

**Installer depuis un magasin ou un paquet** (le plus simple) :

- Linux, Snap Store : `sudo snap install realbank`, ou cherchez « RealBank » dans la logithèque d'Ubuntu ([snapcraft.io/realbank](https://snapcraft.io/realbank)) ;
- Linux, Flatpak : téléchargez `realbank-<version>-x86_64.flatpak` dans la [dernière version publiée](https://github.com/nathanael-h/realbank/releases/latest), puis `flatpak install --user realbank-*.flatpak` ;
- Windows : téléchargez `RealBank-<version>-windows.zip` dans la [dernière version publiée](https://github.com/nathanael-h/realbank/releases/latest), décompressez-le et lancez `RealBank\RealBank.exe`. Les préférences sont gardées dans `%APPDATA%\realbank`.

Avec le Snap, pour ouvrir des comptes sur une clé USB ou un disque externe : `sudo snap connect realbank:removable-media`.

**Depuis le code source.** RealBank a besoin de Python 3.10 ou plus récent, de GTK 4 et de PyGObject. La plupart des distributions les fournissent :

| Distribution | Commande |
|---|---|
| Arch, Manjaro | `sudo pacman -S python-gobject gtk4` |
| Debian, Ubuntu | `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0` |
| Fedora | `sudo dnf install python3-gobject gtk4` |

**Essayer sans installer.** Depuis le dossier de RealBank :

```sh
python3 -m realbank
python3 -m realbank "~/Documents/Comptes/Compte courant.rbk"   # ouvre directement un compte
```

**Installer pour votre utilisateur** (sans droits administrateur) :

```sh
./install.sh
```

Le script installe trois choses :

- la commande `realbank` dans `~/.local/bin` ;
- l'entrée **RealBank** dans le menu des applications ;
- l'association des fichiers `.rbk`, pour qu'un double-clic sur un compte l'ouvre dans RealBank.

Pour désinstaller : `./install.sh --remove`. Vos comptes et vos préférences sont conservés.

**Langue.** L'interface est en français ou en anglais selon la langue du système. Pour la changer, allez dans **Préférences › Démarrage › Langue de l'interface**, puis relancez RealBank.

## 2. Récupérer vos comptes RealBank

1. Sur le Mac, copiez vos fichiers `.rbk`. Ils sont souvent dans `Documents/Comptes RealBank`. Copiez aussi vos pièces jointes, si vous en aviez.
2. Sur Linux, placez-les dans un même dossier, par exemple `~/Documents/Comptes RealBank Mac`. RealBank propose ce dossier par défaut s'il existe.
3. Ouvrez chaque compte avec **Fichier › Ouvrir un compte…** (Ctrl+O).

**Gardez les comptes liés par des virements internes dans le même dossier.** RealBank Mac notait l'emplacement de l'autre compte sous forme de chemin Mac (`Macintosh HD:Users:…`). RealBank retrouve ce compte par son nom de fichier, à côté du compte ouvert ou dans le dossier parent.

**Vos fichiers restent compatibles avec RealBank Mac.** RealBank écrit dans le même format et recalcule les soldes que RealBank Mac affiche. Vous pouvez donc rouvrir un compte sur un Mac.

**Comptes protégés par un mot de passe.** RealBank vous propose trois choix ; voir [§ 17](#17-sauvegardes-et-sécurité).

## 3. Les notions de base

**Les trois soldes.** Chaque opération a un statut :

| Statut | Signification | Couleur par défaut |
|---|---|---|
| **Pointé** | L'opération figure sur le relevé de la banque. | bleu |
| **Engagé** | Vous l'avez faite (chèque émis, paiement par carte), mais la banque ne l'a pas encore passée. | vert |
| **Prévu** | Elle aura lieu plus tard (loyer du mois prochain, échéance). | rouge |

Les trois soldes partent du **solde initial** du compte :

- **Banque** : solde initial + opérations pointées. Il doit correspondre au relevé de votre banque.
- **Engagé** : solde initial + opérations pointées et engagées. C'est ce dont vous disposez réellement.
- **Prévu** : solde initial + toutes les opérations. C'est votre solde après les opérations prévues.

**Postes.** Un poste est une catégorie : Alimentation, Loyer, Salaire… Chaque poste peut avoir :

- un budget mensuel ;
- une couleur, utilisée dans les graphiques ;
- un type, Dépense ou Recette.

**Groupes de postes.** Un groupe additionne plusieurs postes dans la balance. Par exemple, le groupe « Domestique » regroupe Alimentation, Entretien et Maison.

**Modes de paiement.** Chèque, Carte, Prélèvement… Un mode peut être relié à un **chéquier**, pour numéroter les chèques automatiquement, ou à une **carte**, pour suivre les débits différés. Trois modes sont réservés :

- **Virement** : les virements internes ;
- **Remise** : les remises de chèques ;
- **Fictif** : les corrections de solde.

**Ventilation.** Une même opération peut être répartie sur plusieurs postes. Exemple : un passage à l'hypermarché réparti entre Alimentation, Maison et Habillement.

**Virement interne.** C'est un virement entre deux de vos comptes, par exemple du compte courant vers le livret. RealBank crée l'opération dans les deux comptes et les garde synchronisées.

## 4. La fenêtre du compte

![Fenêtre du compte](images/fenetre-compte.png)

De haut en bas, la fenêtre contient :

- **La barre de menus** : Fichier, Édition, Compte, Utilitaires, Contact, Fenêtre, Aide.
- **La barre d'outils**, avec les commandes les plus courantes :

  | Bouton | Action |
  |---|---|
  | Ajouter | nouvelle opération |
  | Modifier | modifier l'opération sélectionnée |
  | Effacer | effacer les opérations sélectionnées |
  | Joindre | joindre un fichier |
  | Configurer | postes, modes, opérations prédéfinies et programmées |
  | Chercher | rechercher des opérations |
  | Imprimer | imprimer le compte |
  | Pointage auto | pointer avec un relevé de la banque |
  | Balance | balance des postes |
  | Banque | paramètres du compte |
  | Préférences | préférences de RealBank |
  | Mes comptes | fenêtre globale |

- **Soldes** : Banque, Engagé et Prévu du compte entier.
- **Cumuls de la sélection** : les mêmes soldes, calculés sur les opérations sélectionnées seulement. Sélectionnez par exemple les opérations d'un relevé pour vérifier son total.
- **Le tableau des opérations**. Ses colonnes :

  | Colonne | Contenu |
  |---|---|
  | Date | date de l'opération |
  | (icônes) | 📎 pièce jointe, 🗒 note, ⇄ virement interne |
  | Libellé | description de l'opération |
  | Poste | catégorie |
  | Mode | mode de paiement |
  | Référence | numéro de chèque, de remise… |
  | Dépense, Recette | montant, dans l'une ou l'autre colonne |
  | Pt | case à cocher : opération pointée |
  | Solde Prog. | solde progressif après l'opération |

  Une opération ventilée affiche un petit triangle. Cliquez dessus pour voir ses lignes de ventilation. Survolez une ligne pour lire sa note, sa pièce jointe et le compte lié.

- **La barre du bas** :
  - **Pièce jointe** et **Note** ouvrent la pièce jointe ou la note de l'opération sélectionnée ;
  - **Recherches** est le menu des recherches enregistrées, avec **Tout afficher** ;
  - le nombre d'opérations affichées ;
  - **BEP / RD** choisit les couleurs du texte : par statut (Banque / Engagé / Prévu) ou par sens (Recettes / Dépenses).

**Sélection.** Clic pour une ligne, Ctrl+clic pour en ajouter, Maj+clic pour une plage, Ctrl+A pour tout sélectionner. Un clic droit ouvre un menu contextuel. Un double-clic ou Entrée modifie l'opération.

Les opérations futures sont surlignées. Par défaut, les plus récentes sont en bas, comme dans RealBank ; ces deux réglages se changent dans les préférences.

## 5. Saisir et modifier des opérations

![Saisie d'une opération ventilée](images/operation.png)

**Nouvelle opération** (Ctrl+N ou bouton **Ajouter**). Le formulaire contient :

| Champ | Contenu |
|---|---|
| Opération prédéfinie | Remplit tout le formulaire d'après une opération prédéfinie (voir [§ 7](#7-configurer-le-compte)). |
| Date | Saisie au format jj/mm/aaaa, ou avec le calendrier. |
| Libellé | Pendant la saisie, les libellés déjà utilisés vous sont proposés. Cliquez sur une proposition pour la reprendre. |
| Poste, Mode | Listes tirées de la configuration du compte. |
| Référence | Si le mode est relié à un chéquier, le bouton **N° de chèque** prend le numéro suivant et avance le chéquier. RealBank vous prévient quand vous utilisez le dernier chèque. |
| Montant | Toujours positif. Choisissez **Débit** ou **Crédit**. La virgule et le point sont acceptés. |
| Statut | Pointé, Engagé ou Prévu. |
| Virement interne | Choisissez l'autre compte. L'opération miroir y est créée : crédit si vous saisissez un débit, et inversement. |
| Pièce jointe | Facture, ticket, PDF… Le fichier reste où il est ; RealBank mémorise seulement son emplacement. |
| Note | Texte libre. |
| Ventilation | Ajoutez des lignes (libellé, poste, montant). La première ligne, **Par défaut**, reçoit automatiquement le reste : montant de l'opération moins les autres lignes. |

Pour enregistrer :

- **Valider** enregistre et ferme le formulaire.
- **Valider et continuer** enregistre et vide le formulaire pour la saisie suivante.

**Modifier** : double-clic, Entrée, Ctrl+Maj+M ou bouton **Modifier**. Pour un virement interne, la modification de la date, du libellé, du poste, de la référence ou du montant est reportée sur l'opération liée de l'autre compte.

**Dupliquer** (Ctrl+D) crée une copie de l'opération sélectionnée, datée d'aujourd'hui, avec « Copie » ajouté au libellé.

**Effacer** (Suppr ou Ctrl+Maj+Suppr) efface les opérations sélectionnées, après confirmation. Un virement interne est aussi effacé dans l'autre compte.

**Chaque modification est enregistrée immédiatement** dans le fichier, comme dans RealBank. Il n'y a pas de commande « Enregistrer ».

## 6. Pointer ses opérations

Le pointage consiste à cocher les opérations qui apparaissent sur le relevé de la banque. Le solde **Banque** doit alors être égal au solde du relevé.

- **À la main** : cochez la case **Pt**. Ou sélectionnez des opérations et faites Ctrl+T (**Pointer / dépointer**).
- **Automatiquement** : bouton **Pointage auto** ou Ctrl+* (voir [§ 11](#11-importer-exporter-imprimer)).

**Répercussion du pointage.** Quand cette préférence est cochée, pointer un virement interne pointe aussi l'opération liée dans l'autre compte.

**Si le solde Banque ne correspond pas au relevé**, voici comment chercher l'erreur :

1. Sélectionnez les opérations du relevé et comparez les **Cumuls de la sélection** avec le total du relevé.
2. Cherchez les opérations pointées par erreur avec **Chercher** : critère Statut = Pointé, sur la période du relevé.
3. Si l'écart vient d'une erreur ancienne impossible à retrouver, utilisez **Utilitaires › Correction du solde pointé**.

## 7. Configurer le compte

Menu **Compte › Postes…**, **Groupes de postes…**, **Modes de paiement…**, etc., ou bouton **Configurer**. Une fenêtre à onglets s'ouvre :

- à gauche, la liste des éléments, avec les boutons **+** (ajouter), **−** (retirer), **↑** et **↓** (ordre) ;
- à droite, les propriétés de l'élément sélectionné.

Cliquez sur **Enregistrer** pour appliquer tous les onglets d'un coup.

| Onglet | Propriétés |
|---|---|
| **Postes** | nom, type (Dépense / Recette), budget mensuel, couleur |
| **Groupes** | nom, type, budget, couleur, postes du groupe (cases à cocher) |
| **Modes de paiement** | nom ; outil (Autre, Chèque, Carte) ; numéro du chéquier ou de la carte associé, en comptant à partir de 0 |
| **Chéquiers** | nom, premier numéro, nombre de chèques, prochain numéro |
| **Cartes** | nom, numéro, date d'expiration, jour d'arrêté (cartes à débit différé), plafond mensuel |
| **Opérations prédéfinies** | modèles d'opérations courantes : libellé, poste, mode, sens, montant, statut, et compte destinataire s'il s'agit d'un virement interne |
| **Opérations programmées** | opérations répétées automatiquement (détail ci-dessous) |

**Opérations programmées.** Exemples : loyer, salaire, abonnements. En plus des champs des opérations prédéfinies, on indique :

- **Début** et **Fin**, ou **Sans fin** ;
- **Tous les** n **Jours / Semaines / Mois / Trimestres / Années** ;
- **Générer … jours avant** : l'opération est créée quelques jours avant son échéance ;
- **Prochaine échéance** : décochez-la pour suspendre la programmation ;
- **Active**.

À l'ouverture du compte, RealBank liste les opérations arrivées à échéance, y compris celles manquées si vous n'avez pas ouvert le compte depuis longtemps :

- **Enregistrer** crée les opérations cochées. Celles que vous décochez ne seront plus proposées.
- **Plus tard** reporte la question à la prochaine ouverture.

**Balises dans les libellés.** Les libellés des opérations prédéfinies et programmées peuvent contenir des balises, remplacées à la création de l'opération :

| Balise | Remplacée par | Exemple pour le 05/11/2008 |
|---|---|---|
| `<M>` | nom du mois | Novembre |
| `<m>` | mois en chiffres | 11 |
| `<A>` | année | 2008 |
| `<a>` | année sur 2 chiffres | 08 |
| `<T>` | trimestre | 4e trimestre |
| `<t>` | trimestre court | T4 |
| `<s>` | numéro de semaine | 45 |
| `<j>` | jour | 05 |
| `<?>` | valeur demandée à la création | — |

Les balises de mois et d'année acceptent un décalage. Par exemple, `Loyer (<M-1>)` donne « Loyer (Octobre) » pour une opération de novembre.

## 8. Paramètres du compte, RIB

Ouvrez **Compte › Paramètres du compte…** (Ctrl+K) ou le bouton **Banque**. Vous y renseignez :

- le **titulaire** : civilité, nom, prénom, adresse ;
- la **banque** : nom, conseiller, téléphone, adresse, site web, domiciliation ;
- le **relevé d'identité bancaire** : code banque, code guichet, numéro de compte, clé, IBAN, BIC.

Le bouton **Vérifier / calculer la clé** :

- contrôle la clé RIB, et la calcule si elle est vide ;
- vérifie l'IBAN, ou le calcule à partir du RIB français.

Deux commandes utilisent ces informations :

- **Compte › Imprimer un RIB…** imprime le relevé d'identité bancaire.
- **Contact › Se connecter à ma banque** ouvre le site web indiqué.

## 9. Chercher

Menu **Compte › Chercher…** (Ctrl+F) ou le bouton **Chercher**. Cochez les critères voulus :

| Critère | Options |
|---|---|
| Libellé, Référence, Note | égal à, différent de, commence par, finit par, contient, ne contient pas. Les majuscules et les accents sont ignorés. |
| Poste | avec **inclure la ventilation** pour chercher aussi dans les lignes ventilées |
| Mode, Statut, Sens | valeur exacte |
| Montant, Date | égal à, différent de, inférieur à, supérieur à, compris entre |
| Avec pièce jointe | oui |

Par défaut, une opération doit respecter **tous** les critères cochés. Cochez **au moins un critère** pour garder les opérations qui en respectent un seul.

Le tableau n'affiche ensuite que les opérations trouvées. La barre du bas indique le nom et le nombre de résultats, et les **Cumuls de la sélection** s'appliquent à ce qui est affiché. **Tout afficher** (Ctrl+Maj+F) revient au compte complet.

**Enregistrer une recherche.** Donnez-lui un nom, puis cliquez sur **Enregistrer la recherche**. Elle apparaît dans le menu **Recherches** de la barre du bas et sert pour tous vos comptes.

## 10. Balance des postes et graphiques

Menu **Compte › Balance des postes…** (Ctrl+B) ou le bouton **Balance**.

1. Choisissez la période (**Du**, **Au**).
2. Si besoin, cochez **Opérations pointées seulement**.
3. Choisissez les postes. Les boutons **Tout cocher**, **Dépenses**, **Recettes** et **Aucun** aident à la sélection.
4. Cliquez sur **Afficher**.

![Balance des postes](images/balance.png)

La fenêtre de résultat a quatre onglets.

**Tableau.** Une ligne par poste et une colonne par mois, puis les colonnes Total, Moyenne mensuelle, Budget et Résultat (moyenne / budget en %).

- Les postes d'un même groupe sont additionnés sur la ligne du groupe. Dépliez-la pour voir le détail.
- Une case **verte** respecte le budget du mois, une case **rouge** le dépasse.
- Les opérations ventilées sont comptées ligne par ligne, chacune dans son poste.

**Histogramme.** La moyenne mensuelle de chaque ligne, dans la couleur du poste. Le trait rouge marque le budget.

**Camembert.** La répartition du total entre les postes.

**Évolution du solde.** La courbe du solde pointé sur la période.

## 11. Importer, exporter, imprimer

**Importer** (Fichier › Importer…, Ctrl+I) ajoute à votre compte les opérations d'un relevé téléchargé sur le site de votre banque. Formats acceptés :

- **OFX** (ou QFX) ;
- **QIF** ;
- **CSV**, sous la forme `date ; libellé ; montant` ou `date ; libellé ; débit ; crédit`. Le séparateur, le délimiteur, l'encodage et la ligne d'en-tête se règlent dans la fenêtre.

Les lignes qui existent déjà dans le compte (même date et même montant) sont décochées. Choisissez le statut, le poste et le mode à donner aux opérations, puis cliquez sur **Importer**.

**Pointage automatique** (bouton **Pointage auto**, Ctrl+*) :

1. Chargez le relevé de la banque.
2. RealBank associe chaque ligne du relevé à une opération **non pointée** de même montant, à quelques jours près. L'écart toléré se règle ; il est de 10 jours par défaut.
3. Vérifiez les correspondances et décochez celles qui sont fausses.
4. Cliquez sur **Pointer**.

Vous pouvez aussi ajouter les lignes sans correspondance comme nouvelles opérations pointées.

**Exporter** (Ctrl+E) enregistre les opérations au format CSV, avec les colonnes Date, Libellé, Poste, Mode, Référence, Montant et Statut. Si plusieurs opérations sont sélectionnées, seule la sélection est exportée. Le fichier s'ouvre dans LibreOffice Calc ou tout autre tableur.

**Imprimer** (Ctrl+P) imprime le compte entier ou une période. Vous pouvez aussi enregistrer en PDF depuis la boîte d'impression.

**Imprimer la sélection** (Ctrl+Alt+P) imprime les opérations sélectionnées, ou le résultat d'une recherche, avec leurs cumuls.

Les options d'impression se règlent dans **Préférences › Impression** : police, en-têtes, lignes, numéros de page, date et heure.

**Enregistrer une copie…** crée une copie du compte, nommée par défaut `Nom_bkp_AAAA-MM-JJ.rbk`.

## 12. Remise de chèques

Menu **Compte › Remise de chèques…** (Ctrl+R).

1. Saisissez la date, le numéro de bordereau et le poste.
2. Pour chaque chèque, saisissez l'émetteur, sa banque et le montant. Le total se met à jour pendant la saisie.
3. Cliquez sur **Valider**.

RealBank crée une opération de crédit de mode **Remise**, ventilée chèque par chèque. Il peut aussi imprimer le bordereau de remise.

## 13. Utilitaires

| Commande | Rôle |
|---|---|
| **Changement groupé…** (Ctrl+G) | Modifie d'un coup les opérations sélectionnées : libellé (remplacement de texte), date, poste, mode, référence, statut, note. Les virements internes ne sont pas modifiés. |
| **Renommer un poste…** | Renomme le poste partout : opérations, ventilations, groupes, opérations prédéfinies et programmées. |
| **Renommer un mode de paiement…** | Même chose pour un mode de paiement. |
| **Supprimer les doublons…** | Affiche les opérations qui ont la même date, le même libellé et le même montant qu'une autre, et propose de les effacer. |
| **Correction du solde pointé…** | Saisissez le solde réel de la banque. RealBank crée une opération pointée de mode **Fictif** qui comble l'écart. |
| **Correction des soldes initiaux…** | Modifie le solde du compte avant sa première opération. |
| **Conversion de devise…** | Multiplie tous les montants par un taux, par exemple 6,55957 pour passer des francs aux euros, et change le symbole monétaire. Une copie de sécurité est faite avant. |
| **Prévisions…** (Ctrl+Maj+V) | Liste les opérations programmées de ce mois-ci et du mois prochain, avec le solde prévu après chacune. |
| **Vérification des cartes…** | Pour chaque carte, sur la période en cours et la précédente (selon le jour d'arrêté) : nombre d'opérations, total dépensé, part non pointée, dépassement du plafond, expiration proche. |
| **Historique des libellés…** (Ctrl+Maj+H) | Les libellés déjà utilisés, avec leur nombre d'utilisations. |
| **Ajouter dans la fenêtre globale** (Ctrl+Maj+A) | Ajoute le compte à « Mes comptes ». |
| **Purge des écritures…** | Retire les opérations pointées jusqu'à une date. Le solde initial est ajusté, donc les soldes restent identiques. Les opérations retirées peuvent être archivées dans un nouveau compte, et une copie de sécurité est faite avant. |
| **Vérifier le fichier…** | Contrôle l'intégrité de la base, les ventilations, les postes et modes inconnus, et les soldes enregistrés pour RealBank. |
| **Mot de passe…** | Retire la protection par mot de passe d'un compte RealBank (voir [§ 17](#17-sauvegardes-et-sécurité)). |

## 14. La fenêtre globale « Mes comptes »

Menu **Fenêtre › Ouvrir / fermer la fenêtre globale** (Ctrl+Maj+W) ou le bouton **Mes comptes**. Elle affiche les soldes Banque, Engagé et Prévu de chacun de vos comptes, et leur total.

- **Ajouter…** et **Retirer** gèrent la liste des comptes.
- Un double-clic sur un compte l'ouvre.
- **Balance consolidée…** calcule la balance des postes sur tous ces comptes à la fois.

Les soldes se mettent à jour à chaque modification d'un compte ouvert. Pour que la fenêtre s'ouvre au démarrage, cochez l'option correspondante dans **Préférences › Démarrage**.

## 15. Préférences

Menu **Édition › Préférences…** (Ctrl+,).

**Démarrage**

- langue de l'interface ;
- compte à ouvrir au démarrage ;
- ouverture de la fenêtre globale au démarrage ;
- copie de sécurité à chaque ouverture d'un compte, et son dossier ;
- dossier des comptes.

**Affichage**

- police du tableau ;
- grille ;
- lignes alternées et leur couleur ;
- opérations futures colorées et leur couleur ;
- ordre d'affichage : les plus récentes en bas ou en haut ;
- couleurs du texte : BEP (Banque / Engagé / Prévu) ou RD (Recettes / Dépenses), et les cinq couleurs correspondantes ;
- symbole monétaire, sa position, séparateur des milliers.

**Impression**

- police ;
- en-têtes de colonnes ;
- lignes horizontales et verticales ;
- numéros de page ;
- date et heure.

**Autres**

- historique des libellés pendant la saisie ;
- répercussion du pointage sur les virements internes ;
- dossiers des pièces jointes et des relevés téléchargés ;
- séparateur, délimiteur et encodage des fichiers CSV.

**Fichier › Réinitialiser les préférences…** remet les réglages par défaut. Vos comptes, la liste de la fenêtre globale et les recherches enregistrées sont conservés.

Les préférences sont enregistrées dans `~/.config/realbank/settings.json`.

## 16. Raccourcis clavier

| Raccourci | Commande |
|---|---|
| Ctrl+Maj+N | Créer un compte |
| Ctrl+O | Ouvrir un compte |
| Ctrl+W | Fermer le compte |
| Ctrl+I / Ctrl+E | Importer / Exporter |
| Ctrl+P | Imprimer |
| Ctrl+Alt+P | Imprimer la sélection |
| Ctrl+Q | Quitter |
| Ctrl+A | Tout sélectionner |
| Ctrl+, | Préférences |
| Ctrl+N | Nouvelle opération |
| Ctrl+D | Dupliquer |
| Ctrl+Maj+M, Entrée, double-clic | Modifier |
| Suppr, Ctrl+Maj+Suppr | Effacer |
| Ctrl+T | Pointer / dépointer |
| Ctrl+R | Remise de chèques |
| Ctrl+J | Joindre un fichier |
| Ctrl+Maj+J | Lire le fichier joint |
| Ctrl+L | Lire la note |
| Ctrl+F | Chercher |
| Ctrl+Maj+F | Tout afficher |
| Ctrl+K | Paramètres du compte |
| Ctrl+Maj+R | Imprimer un RIB |
| Ctrl+B | Balance des postes |
| Ctrl+* | Pointage automatique |
| Ctrl+G | Changement groupé |
| Ctrl+Maj+V | Prévisions |
| Ctrl+Maj+H | Historique des libellés |
| Ctrl+Maj+A | Ajouter dans la fenêtre globale |
| Ctrl+Maj+W | Fenêtre globale |
| F1 | Ce manuel |

## 17. Sauvegardes et sécurité

**Faites des sauvegardes.** Chaque modification est écrite immédiatement dans le fichier. Trois moyens complémentaires :

- cochez **Préférences › Démarrage › Copie de sécurité à chaque ouverture** ;
- utilisez **Fichier › Enregistrer une copie…** avant une grosse manipulation ;
- sauvegardez régulièrement votre dossier de comptes sur un autre support.

Les utilitaires risqués font eux-mêmes une copie avant de modifier le compte : conversion de devise, purge, retrait du mot de passe. La copie est placée dans le dossier des copies de sécurité ou, à défaut, à côté du compte, sous le nom `Nom_bkp_AAAA-MM-JJ.rbk`.

**Mot de passe RealBank Mac.** Le mot de passe de RealBank Mac ne chiffre pas vos données : il empêchait seulement RealBank Mac d'ouvrir le fichier. RealBank ne sait pas le vérifier. À l'ouverture d'un compte protégé, il propose trois choix :

- **Lecture seule** : consultation sans aucune modification possible ;
- **Ouvrir** : le compte est modifiable et la protection reste en place pour RealBank ;
- **Retirer la protection** : la protection est supprimée, après une copie de sécurité.

**Pour protéger réellement vos comptes**, chiffrez votre dossier personnel (option de l'installateur de la plupart des distributions) ou le dossier des comptes, par exemple avec un coffre Cryptomator, gocryptfs ou Vaults (GNOME). Ne laissez pas vos fichiers `.rbk` sur une clé USB ou un cloud non chiffré.

**Un seul programme à la fois.** N'ouvrez pas le même compte dans RealBank et dans un autre programme en même temps. Si vos comptes sont dans un dossier synchronisé (Nextcloud, Syncthing…), fermez-les sur un ordinateur avant de les ouvrir sur un autre.

## 18. Différences avec RealBank

**Ce qui est identique :**

- le format des fichiers `.rbk` : ouverture et écriture directes, compatibles dans les deux sens ;
- la fenêtre de compte et les trois soldes ;
- les postes, groupes et budgets ;
- les modes de paiement, chéquiers et cartes ;
- les opérations prédéfinies et programmées, avec leurs balises ;
- la ventilation ;
- les virements internes et la répercussion du pointage ;
- les pièces jointes et les notes ;
- la recherche multicritère et les recherches enregistrées ;
- la balance des postes et les graphiques ;
- le pointage automatique ;
- l'import, l'export et l'impression ;
- les utilitaires et la fenêtre globale.

**Ce qui change :**

- **Mot de passe** : non vérifié (voir [§ 17](#17-sauvegardes-et-sécurité)). RealBank ne crée pas de nouveaux mots de passe.
- **Groupes de comptes (`.gbs`) et bordereaux de remise (`.chq`)** : ces fichiers propres à RealBank Mac ne sont pas lus. La liste « Mes comptes » et les recherches enregistrées sont gardées dans les préférences de RealBank.
- **Chemins Mac** : les comptes liés et les pièces jointes sont retrouvés par leur nom de fichier. Gardez-les à côté du compte ou dans le dossier des pièces jointes.
- **Menu Édition** : couper, copier et coller fonctionnent comme partout sous Linux, avec Ctrl+X, Ctrl+C et Ctrl+V dans les champs de saisie.
- **Raccourcis** : la touche Cmd du Mac devient Ctrl.

## 19. Questions fréquentes

**Les montants affichés diffèrent de ceux de RealBank.**
Vérifiez que vous comparez le même solde (Banque, Engagé ou Prévu) et qu'aucune recherche n'est active : si la barre du bas indique « Sélection », cliquez sur **Tout afficher**. Lancez ensuite **Utilitaires › Vérifier le fichier…**.

**« Le compte lié est introuvable » lors d'un virement.**
L'autre compte n'est pas dans le même dossier que celui-ci, ni dans le dossier parent. Rapprochez les deux fichiers. Les noms de fichiers doivent rester ceux qu'ils avaient dans RealBank.

**La pièce jointe est introuvable.**
Copiez le fichier à côté du compte, ou indiquez son dossier dans **Préférences › Autres › Dossier des pièces jointes**.

**Le relevé importé ne donne aucune opération.**
Pour un fichier CSV, vérifiez le séparateur (souvent `;`), l'encodage (souvent Windows ANSI pour les banques françaises) et l'option **Ignorer la 1re ligne**. La date doit être dans la première colonne et le libellé dans la deuxième.

**Comment revenir en arrière après une erreur ?**
Il n'y a pas de commande Annuler. Corrigez l'opération, ou reprenez la dernière copie de sécurité.

**Puis-je encore ouvrir mes comptes avec RealBank ?**
Oui. Les fichiers restent au format RealBank et les soldes enregistrés sont tenus à jour.

---

RealBank est un logiciel libre, distribué sous licence GNU GPL version 3 ou ultérieure.

- Il reprend le fonctionnement de RealBank, de Pierre-Jean Goulier (Realworks).
- La documentation du format des fichiers doit beaucoup au projet MacBanque.
- Le détail technique du format est dans [FORMAT.md](FORMAT.md).
