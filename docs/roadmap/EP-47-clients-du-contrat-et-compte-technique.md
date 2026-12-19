---
id: EP-47
titre: Employer Waterfall par son contrat depuis un autre programme que le front — au nom d'une personne qui y consent, ou sous un compte technique qui répond de ses actes
statut: à planifier
depend_de: EP-39
famille: front, back
issue:
---

# EP-47 — Clients du contrat et compte technique

## Objet

Le contrat d'interface est publié pour qu'on s'intègre à Waterfall, mais seul le front peut
aujourd'hui s'en servir : lui seul reçoit un jeton que le service accepte, et tout compte désigne
une personne qui se connecte. Un programme qui synchronise des coûts à chaque revue périodique doit
emprunter le compte de quelqu'un, dont il prend tous les droits et sous le nom duquel le journal
d'audit inscrit ses actes. Cet EPIC ouvre la porte une fois, pour tout programme : un client du
contrat se déclare dans le fournisseur d'identité, agit au nom de la personne qui s'y connecte et y
consent, ou sous un compte technique qui ne désigne personne, et le journal dit par quel client
chaque acte est passé.

Il naît de cinq demandes de spécification du 2026-12-09 (#6014 à #6018), que l'auteur a sorties de
la révision 1.0.14 le 2026-12-13 pour en faire un EPIC. Son cadrage commence le 2026-12-19. Il
vient après EP-39, qui modifie le même module des comptes et porte le contrat en 1.8.0.

## Ce qui en fait partie

- le compte technique (#6014) : déclaré dans la console du fournisseur d'identité, rattaché dans
  Waterfall par un gestionnaire de comptes, avec son libellé puis ses rôles ; refusé tant qu'il
  n'est pas rattaché ; hors du décompte du dernier administrateur ;
- les clients du contrat autres que le front (#6015) : déclarés dans le fournisseur d'identité,
  évalués comme le compte sous lequel ils agissent, sans opération réservée ; le consentement de
  la personne à sa première connexion par un tel client, et son retrait ;
- l'emploi du contrat par un programme, qui n'est pas un échange hors liste (#6016) ;
- la session d'un client du contrat et celle d'un compte technique (#6017) : les délais d'une
  personne, la déconnexion et le retrait de l'accord qui closent les sessions ouvertes par un
  client, aucun jeton de rafraîchissement pour un compte technique ;
- le client inscrit au journal d'audit (#6018), et lu à son écran.

## Ce qui n'en fait pas partie

- tout programme qui emploie le contrat : cet EPIC livre la porte et sa preuve, aucun client ;
- la création d'un client ou d'un secret depuis un écran de Waterfall — écartée par l'auteur le
  2026-12-19 : elle se fait dans la console du fournisseur d'identité ;
- une opération du contrat réservée à un client, ou un droit tiré du client — contre #6015 ;
- l'extraction de l'ERP (FLX-08), qui reste hors de Waterfall (#6016).

## Exigences réalisées

Le cadrage précède la spécification (décision de l'auteur du 2026-12-13, comme pour EP-30, EP-44,
EP-45 et EP-46) : leur texte entrera à la révision que ce cadrage arrête. Les US porteront, là où
le texte manque, un « Vérif proposé », que son issue `specification` soumet à l'auteur ; il rédige
la révision avant les lots qui en dépendent, et les critères reprennent alors son texte mot pour
mot. Cinq issues `specification`, chacune avec sa proposition et, en commentaire du 2026-12-19, ce
que le cadrage y ajoute :

- #6014 — exigence nouvelle, « Compte technique » (§3.4.2.1) ; par conséquence `WF-ADM-0120-A` (le
  décompte du dernier administrateur ne retient que les comptes de personnes), `WF-ADM-0050-A`
  (l'origine « compte technique ») et le glossaire ;
- #6015 — exigence nouvelle, « Clients du contrat » (§4.2.2), et `WF-ARC-0030-A` ;
- #6016 — `WF-INTF-0150-A`, l'introduction du tableau 3 et le tableau 4 ;
- #6017 — `WF-SEC-0020-A` ;
- #6018 — `WF-SEC-0030-A`.

Le tableau des exigences, leur portée et leurs US s'écrivent avec les US.

## Opérations du contrat

À arrêter avec les US. Les opérations des comptes (`listUsers`, `getUser`, `updateUser`,
`setUserActivation`, `anonymizeUser`, `setUserAccessRoles`) et celles du journal d'audit
(`listAuditEvents`, `listAuditFacets`) sont touchées ; le rattachement d'un compte technique n'a
pas d'opération aujourd'hui, et `createUser` crée un compte local dans le fournisseur d'identité.

## Préalables

EP-39 livré, pour tirer `epic/EP-47` de `main`. La révision de la spécification qui porte #6014 à
#6018, par l'auteur, avant les lots qui en dépendent.

## Définition de fini

À établir au cadrage.

## Décisions du cadrage

Décidé par l'auteur le 2026-12-19, chacune avec son option écartée ; la conception les reprendra :

- **Un compte technique se déclare dans la console du fournisseur d'identité et se rattache dans
  Waterfall.** Waterfall ne reçoit jamais son secret, et son compte de service auprès du
  fournisseur garde ses droits. Écartés : la création depuis l'écran des comptes, qui ferait passer
  le secret par Waterfall et lui donnerait la gestion des clients du fournisseur ; l'admission
  d'office à la première requête, sans geste dans Waterfall.
- **Un compte technique porte tout rôle, mais n'est pas retenu comme dernier administrateur.** Il
  reste toujours une personne capable d'administrer. Écartés : le compter comme tout compte ; lui
  interdire les rôles d'administration, contre `WF-ADM-0020-A`.
- **Une personne consent à sa première connexion par un client autre que le front**, et peut
  retirer son accord, ce qui clôt ses sessions ouvertes par ce client. Écarté : tenir la
  déclaration du client par l'administrateur pour l'accord de chaque personne.
- **EP-47 dépend d'EP-39.** Écartés : attendre aussi EP-36 ; ne dépendre de rien et régler le
  conflit sur le module des comptes à la reprise de `main`.

## Conception

À établir au cadrage, après les US.
